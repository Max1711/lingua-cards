"""Импорт слов из XLSX (Сценарий 12 ТЗ: отчёт + дедупликация).

Запуск:
    python -m scripts.import_words data/English_words.xlsx [--publish] [--dry-run]

--publish  сразу переводит слова в status=published (доступны ученикам)
--dry-run  только валидация и отчёт, без записи в БД
"""
import argparse
import asyncio
import re
import unicodedata
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.models import Category, Level, Word

LEVEL_CODES = {"A1": 1, "A2": 2, "B1": 3, "B2": 4}

POS_MAP = {
    "n": "noun", "v": "verb", "adj": "adjective", "adv": "adverb",
    "prep": "preposition", "conj": "conjunction", "det": "determiner",
    "pron": "pronoun", "exclam": "exclamation", "number": "number",
    "phr v": "phrasal_verb", "prep phr": "prepositional_phrase",
    "mv": "modal_verb", "av": "auxiliary_verb", "n pi": "noun_plural",
}

EXPECTED_HEADERS = {"_word_", "part of speech", "level", "transcription", "description", "category"}


def normalize_pos(raw: str) -> str | None:
    """'n& v' -> 'noun'; 'adj, adv& prep' -> 'adjective'. None, если не распознано."""
    raw_l = raw.strip().lower()
    if raw_l in POS_MAP:
        return POS_MAP[raw_l]
    first = re.split(r"[&,/]", raw_l)[0].strip()
    return POS_MAP.get(first)


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s or "category"


def read_rows(path: Path):
    """Возвращает список dict со значениями строки, пропуская плавающие заголовки."""
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = []
    for row in ws.iter_rows(values_only=True):
        if row is None or all(c is None for c in row):
            continue
        cells = [str(c).strip() if c is not None else "" for c in row]
        # плавающие строки-заголовки и битая строка word="Word"
        if cells[0].lower() == "_word_" or set(c.lower() for c in cells[:1]) == {"_word_"} and cells[4].lower() == "description":
            continue
        if not cells[0]:
            continue
        rows.append(dict(zip(
            ["_word_", "pos_raw", "level", "transcription", "description", "category"], cells[:6]
        )))
    return rows


async def import_words(path: Path, publish: bool, dry_run: bool) -> None:
    rows = read_rows(path)
    errors: list[str] = []
    seen_in_file: set[tuple] = set()
    to_insert: list[dict] = []
    category_names: set[str] = set()

    async with SessionLocal() as db:
        levels = {l.code: l.id for l in (await db.execute(select(Level))).scalars()}
        existing = set((await db.execute(
            select(Word.word, Word.part_of_speech, Word.level_id)
        )).all())
        existing_categories = {c.name: c for c in (await db.execute(select(Category))).scalars()}

        for i, r in enumerate(rows, start=2):  # +2: строка excel + заголовок
            level_code = r["level"].upper().replace(" ", "")
            if level_code not in LEVEL_CODES:
                errors.append(f"строка {i}: неизвестный уровень '{r['level']}' ({r['word']})")
                continue
            pos = normalize_pos(r["pos_raw"])
            if pos is None:
                errors.append(f"строка {i}: неизвестная часть речи '{r['pos_raw']}' ({r['word']})")
                continue
            if not r["description"]:
                errors.append(f"строка {i}: пустое description ({r['word']})")
                continue

            key = (r["_word_"].lower(), pos, levels[level_code])
            if key in seen_in_file or key in existing:
                continue  # дубликат в файле или уже в БД
            seen_in_file.add(key)

            category = r["category"] or "Uncategorized"
            category_names.add(category)
            to_insert.append({
                "_word_": r["_word_"],
                "part_of_speech": pos,
                "pos_raw": r["pos_raw"],
                "level_id": levels[level_code],
                "transcription": r["transcription"] or None,
                "description": r["description"],
                "category_name": category,
                "status": "published" if publish else "draft",
            })

        if not dry_run:
            # категории: get_or_create (заодно первичная дедупликация по имени)
            cat_by_name: dict[str, Category] = {}
            for name in sorted(category_names):
                if name in existing_categories:
                    cat_by_name[name] = existing_categories[name]
                else:
                    slug = slugify(name)
                    while await db.scalar(select(Category.id).where(Category.slug == slug)):
                        slug += "-" + str(len(slug))
                    cat = Category(name=name, slug=slug)
                    db.add(cat)
                    cat_by_name[name] = cat
            await db.flush()

            words = [
                Word(
                    word=r["_word_"], part_of_speech=r["part_of_speech"], pos_raw=r["pos_raw"],
                    level_id=r["level_id"], transcription=r["transcription"],
                    description=r["description"], category_id=cat_by_name[r["category_name"]].id,
                    status=r["status"],
                )
                for r in to_insert
            ]
            for i in range(0, len(words), 500):
                db.add_all(words[i:i + 500])
                await db.flush()
            await db.commit()

    # ---- отчёт (формат по Сценарию 12) ----
    total = len(rows)
    print(f"\nВсего строк прочитано: {total}")
    print(f"К импорту: {len(to_insert)}")
    print(f"Дубликатов пропущено (в файле/БД): {total - len(to_insert) - len(errors)}")
    print(f"Ошибок: {len(errors)}")
    for e in errors[:50]:
        print("  -", e)
    if len(errors) > 50:
        print(f"  ... и ещё {len(errors) - 50}")
    print(f"Категорий использовано: {len(category_names)}")
    if dry_run:
        print("[dry-run] изменения не сохранены")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("file", type=Path)
    p.add_argument("--publish", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    asyncio.run(import_words(a.file, a.publish, a.dry_run))