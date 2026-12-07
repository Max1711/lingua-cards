"""Импорт примеров из XLSX (колонки Example 1, Example 2, Example 3).

Запуск:
    python -m scripts.import_examples --dry-run ../data/English_words.xlsx
    python -m scripts.import_examples ../data/English_words.xlsx
"""
import argparse
import asyncio

import openpyxl
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.models import Level, Word, WordExample


EXAMPLE_COLUMNS = ["Example 1", "Example 2", "Example 3"]


def normalize_text(s) -> str | None:
    """Заменяет неразрывные пробелы (\\xa0) на обычные и чистит текст."""
    if s is None:
        return None
    s = str(s).replace("\xa0", " ").strip()
    return s or None


async def import_examples(file_path: str, dry_run: bool = False):
    print(f"📂 Читаю файл: {file_path}")
    wb = openpyxl.load_workbook(file_path, read_only=True)
    ws = wb.active

    # Читаем заголовки из первой строки
    header_row = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
    headers = [str(h).strip() if h else "" for h in header_row]
    col_idx = {name: i for i, name in enumerate(headers) if name}

    # Проверяем обязательные колонки
    required = ["_Word_", "Level", "Example 1"]
    missing = [c for c in required if c not in col_idx]
    if missing:
        print(f"❌ Не найдены колонки: {missing}")
        print(f"   Доступные колонки: {list(col_idx.keys())}")
        return

    pos_col = "Part of speech" if "Part of speech" in col_idx else None

    # Загружаем справочники и слова из БД в память для быстрого поиска
    print("📚 Загружаю слова из БД…")
    async with SessionLocal() as db:
        levels_result = await db.execute(select(Level))
        levels = {lvl.code: lvl.id for lvl in levels_result.scalars().all()}

        words_result = await db.execute(select(Word))
        # Два индекса поиска: точный (word + level + pos_raw) и запасной (word + level)
        words_exact = {}
        words_fallback = {}
        for w in words_result.scalars().all():
            words_exact[(w.word.lower(), w.level_id, w.pos_raw)] = w
            words_fallback.setdefault((w.word.lower(), w.level_id), []).append(w)

    print(f"   Уровней: {len(levels)}, слов в БД: {len(words_exact)}")

    # Статистика
    stats = {
        "rows": 0,
        "words_matched": 0,
        "words_not_found": [],
        "examples_added": 0,
        "examples_skipped_dup": 0,
        "examples_word_missing": [],
        "examples_too_long": 0,
    }

    # Первый проход: собираем примеры в памяти
    collected = []  # (word_id, sentence, sort_order)
    print("🔍 Обрабатываю строки…")
    for row in ws.iter_rows(min_row=2, values_only=True):
        stats["rows"] += 1

        raw_word = row[col_idx["_Word_"]]
        raw_level = row[col_idx["Level"]]
        if not raw_word or not raw_level:
            continue

        word_str = normalize_text(raw_word)
        level_code = str(raw_level).strip()
        level_id = levels.get(level_code)
        if not word_str or level_id is None:
            continue

        # Ищем слово в БД: сначала точное совпадение, потом по word+level
        word = None
        if pos_col:
            pos_raw = str(row[col_idx[pos_col]]).strip() if row[col_idx[pos_col]] else None
            word = words_exact.get((word_str.lower(), level_id, pos_raw))
        if word is None:
            candidates = words_fallback.get((word_str.lower(), level_id), [])
            word = candidates[0] if candidates else None

        if word is None:
            stats["words_not_found"].append(word_str)
            continue

        stats["words_matched"] += 1

        # Собираем непустые примеры
        for i, col_name in enumerate(EXAMPLE_COLUMNS):
            if col_name not in col_idx:
                continue
            example = normalize_text(row[col_idx[col_name]])
            if not example:
                continue

            # Проверка: слово (или его основа) присутствует в примере
            stem = word_str[:4].lower() if len(word_str) >= 4 else word_str.lower()
            if stem not in example.lower():
                stats["examples_word_missing"].append((word_str, example[:60]))

            # Проверка длины (по ТЗ п. 2.5 — до ~12 слов; берём запас до 15)
            if len(example.split()) > 15:
                stats["examples_too_long"] += 1

            collected.append((word.id, example, i + 1))

    # Отчёт
    print(f"\n📊 Отчёт:")
    print(f"   Строк обработано:            {stats['rows']}")
    print(f"   Слов найдено в БД:           {stats['words_matched']}")
    print(f"   Слов НЕ найдено:             {len(stats['words_not_found'])}")
    print(f"   Примеров собрано:            {len(collected)}")
    print(f"   Примеров без слова в тексте: {len(stats['examples_word_missing'])}")
    print(f"   Примеров длиннее 15 слов:    {stats['examples_too_long']}")

    if stats["words_not_found"]:
        sample = stats["words_not_found"][:10]
        print(f"\n⚠️  Слова не найдены в БД (первые 10): {sample}")

    if stats["examples_word_missing"]:
        print(f"\n⚠️  Примеры, где слово не найдено в тексте (первые 5):")
        for w, ex in stats["examples_word_missing"][:5]:
            print(f"   '{w}': {ex}…")

    if dry_run:
        print("\n🔍 DRY RUN — ничего не записано в БД")
        return

    # Второй проход: запись в БД с пропуском дубликатов
    print("\n💾 Записываю примеры в БД…")
    async with SessionLocal() as db:
        # Загружаем существующие примеры для быстрой проверки дубликатов
        existing_result = await db.execute(select(WordExample.word_id, WordExample.sentence))
        existing = {(wid, s) for wid, s in existing_result.all()}

        for word_id, sentence, sort_order in collected:
            if (word_id, sentence) in existing:
                stats["examples_skipped_dup"] += 1
                continue
            existing.add((word_id, sentence))

            db.add(WordExample(
                word_id=word_id,
                sentence=sentence,
                audio_url=None,
                video_clip_id=None,
                sort_order=sort_order,
            ))
            stats["examples_added"] += 1

        await db.commit()

    print(f"\n✅ Добавлено примеров:   {stats['examples_added']}")
    print(f"⏭️  Пропущено дубликатов: {stats['examples_skipped_dup']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Импорт примеров из XLSX")
    parser.add_argument("file", help="Путь к XLSX-файлу")
    parser.add_argument("--dry-run", action="store_true", help="Только отчёт, без записи в БД")
    args = parser.parse_args()
    asyncio.run(import_examples(args.file, args.dry_run))