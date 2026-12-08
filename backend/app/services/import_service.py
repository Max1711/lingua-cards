"""Импорт CSV/XLSX через API с предпросмотром и отчётом (ТЗ п. 3.4).

Логика сопоставления: стабильный ключ = нормализованное написание + часть речи + уровень
(+ описание как «значение», чтобы разные смыслы не сливались — ТЗ п.3.3).
Частичный импорт: корректные строки сохраняются, ошибочные — только в отчёт.
Обновление контента не трогает user_word_progress (ТЗ п.3.4/10).
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Category, Level, Word, WordCategory, WordExample

VALID_LEVELS = {"A1", "A2", "B1", "B2"}
VALID_POS = {
    "noun", "verb", "adjective", "adverb", "preposition", "conjunction",
    "determiner", "pronoun", "exclamation", "number", "phrasal_verb",
    "prepositional_phrase", "modal_verb", "auxiliary_verb", "noun_plural",
}

HEADER_ALIASES = {
    "word": "word", "_word_": "word",
    "part of speech": "pos", "pos": "pos",
    "level": "level",
    "transcription": "transcription",
    "description": "description", "definition": "description",
    "category": "category", "categories": "category",
    "image": "image", "image_url": "image",
    "dictionary audio": "audio", "audio": "audio", "audio_dict_url": "audio",
    "example1": "example1", "example 1": "example1",
    "example2": "example2", "example 2": "example2",
    "id": "external_ref", "external_id": "external_ref",
}


def normalize_word(text: str) -> str:
    s = unicodedata.normalize("NFKC", text or "").strip().lower()
    return re.sub(r"\s+", " ", s)


def parse_table(content: bytes, filename: str) -> list[dict[str, str]]:
    """Разбирает XLSX или CSV в список dict по каноническим именам полей."""
    suffix = Path(filename or "").suffix.lower()
    if suffix in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        ws = wb[wb.sheetnames[0]]
        rows_iter = ws.iter_rows(values_only=True)
    else:
        text = content.decode("utf-8-sig", errors="replace")
        rows_iter = csv.reader(io.StringIO(text))

    raw_rows = [r for r in rows_iter if r and any(c not in (None, "") for c in r)]
    if not raw_rows:
        return []

    header = [str(h).strip().lower() if h is not None else "" for h in raw_rows[0]]
    keys = [HEADER_ALIASES.get(h, h) for h in header]
    out = []
    for row in raw_rows[1:]:
        record = {}
        for i, key in enumerate(keys):
            v = row[i] if i < len(row) else None
            record[key] = str(v).strip() if v is not None else ""
        out.append(record)
    return out


def _split_categories(raw: str) -> list[str]:
    parts = re.split(r"[;,]| and ", raw or "")
    return [p.strip() for p in parts if p.strip()]


async def _validate(db: AsyncSession, records: list[dict]) -> dict:
    """Возвращает предпросмотр: new/update/duplicate/error/warning по каждой строке."""
    levels = {l.code: l.id for l in (await db.execute(select(Level))).scalars()}
    existing_words = (await db.execute(
        select(Word.id, Word.word, Word.part_of_speech, Word.level_id, Word.description)
    )).all()
    # индекс для дедупликации: (norm_word, pos, level_id)
    index = {(normalize_word(w), pos, lvl): wid for wid, w, pos, lvl, _ in existing_words}
    desc_by_id = {wid: d for wid, _, _, _, d in existing_words}

    seen_in_file: dict[tuple, int] = {}
    items = []
    counts = {"new": 0, "update": 0, "duplicate": 0, "error": 0, "warning": 0}

    for line_no, rec in enumerate(records, start=2):  # строка 1 — заголовок
        errors, warnings = [], []
        word_raw = rec.get("word", "")
        pos_raw = rec.get("pos", "")
        level_raw = (rec.get("level", "") or "").upper()[:2]
        description = rec.get("description", "")
        norm = normalize_word(word_raw)

        if not norm:
            errors.append({"row": line_no, "field": "Word", "reason": "empty required field"})
        if not pos_raw:
            errors.append({"row": line_no, "field": "Part of speech", "reason": "empty required field"})
        if level_raw not in VALID_LEVELS:
            errors.append({"row": line_no, "field": "Level",
                           "reason": f"invalid level '{level_raw}' (expected A1/A2/B1/B2)"})
        if not description:
            errors.append({"row": line_no, "field": "Description", "reason": "empty required field"})

        level_id = levels.get(level_raw)
        if level_raw in VALID_LEVELS and level_id is None:
            errors.append({"row": line_no, "field": "Level", "reason": "level not found in DB"})

        cats = _split_categories(rec.get("category", ""))
        key = (norm, pos_raw.lower(), level_id)
        action = "new"
        if key in seen_in_file:
            action = "duplicate"
            warnings.append({"row": line_no, "field": "Word",
                             "reason": f"duplicate of row {seen_in_file[key]} in this file"})
        elif key in index:
            action = "update" if desc_by_id.get(index[key], "") != description else "unchanged"

        examples = [rec.get("example1", ""), rec.get("example2", "")]
        present_examples = [e for e in examples if e]
        if action == "new" and len(present_examples) < 2:
            warnings.append({"row": line_no, "field": "Examples",
                             "reason": "fewer than 2 examples; cannot publish yet (ТЗ п.3.2)"})
        for e in present_examples:
            if len(e.split()) > 12:
                warnings.append({"row": line_no, "field": "Examples",
                                 "reason": f"example longer than ~12 words: '{e[:40]}...'"})

        counts_row = {"new": 1, "update": 1, "duplicate": 1}.get(action, 0)
        if errors:
            status = "error"
            counts["error"] += 1
        elif action == "duplicate":
            status = "duplicate"
            counts["duplicate"] += 1
        else:
            status = action
            if counts_row:
                counts[action] = counts.get(action, 0) + counts_row
        if warnings:
            counts["warning"] += len(warnings)
        else:
            pass

        if action != "duplicate" and not errors:
            seen_in_file[key] = line_no

        items.append({
            "row": line_no, "word": word_raw, "action": status,
            "level": level_raw, "categories": cats,
            "errors": errors, "warnings": warnings,
        })

    return {"summary": counts, "total_rows": len(records), "items": items}


async def preview(db: AsyncSession, content: bytes, filename: str = "") -> dict:
    records = parse_table(content, filename)
    return await _validate(db, records)


async def apply(db: AsyncSession, content: bytes, filename: str = "") -> dict:
    """Частичный импорт: сохраняет корректные строки, ошибки собирает в отчёт."""
    records = parse_table(content, filename)
    report = await _validate(db, records)

    levels = {l.code: l.id for l in (await db.execute(select(Level))).scalars()}
    existing = (await db.execute(
        select(Word.id, Word.word, Word.part_of_speech, Word.level_id)
    )).all()
    index = {(normalize_word(w), pos.lower(), lvl): wid for wid, w, pos, lvl in existing}

    created = updated = skipped = 0
    imported_items = []
    for item in report["items"]:
        if item["action"] not in ("new", "update"):
            skipped += 1
            continue
        rec = records[item["row"] - 2]
        norm = normalize_word(item["word"])
        pos = rec.get("pos", "").lower()
        level_id = levels.get(item["level"])
        key = (norm, pos, level_id)

        cat_ids = []
        for cname in item["categories"]:
            slug = re.sub(r"[^a-z0-9]+", "-", cname.lower()).strip("-")[:140] or "category"
            cat = (await db.execute(select(Category).where(Category.slug == slug))).scalar_one_or_none()
            if cat is None:
                cat = Category(name=cname[:120], slug=slug)
                db.add(cat)
                await db.flush()
            cat_ids.append(cat.id)

        if key in index:
            word = await db.get(Word, index[key])
            if word is None:
                continue
            word.transcription = rec.get("transcription") or word.transcription
            word.description = rec.get("description") or word.description
            word.image_url = rec.get("image") or word.image_url
            word.audio_dict_url = rec.get("audio") or word.audio_dict_url
            # ВАЖНО: stage/next_review_at/counters пользователя не трогаем (ТЗ п.3.4/10)
            updated += 1
        else:
            word = Word(
                word=rec.get("word", "").strip(), part_of_speech=pos, pos_raw=rec.get("pos"),
                level_id=level_id, transcription=rec.get("transcription") or None,
                description=rec.get("description", ""),
                category_id=cat_ids[0] if cat_ids else None,
                image_url=rec.get("image") or None, audio_dict_url=rec.get("audio") or None,
                status="draft",  # публикация — после проверки примеров
            )
            db.add(word)
            await db.flush()
            index[key] = word.id
            created += 1

        # категории m2m (ТЗ п.3.3)
        linked = set((await db.execute(
            select(WordCategory.category_id).where(WordCategory.word_id == word.id)
        )).scalars().all())
        for cid in cat_ids:
            if cid not in linked:
                db.add(WordCategory(word_id=word.id, category_id=cid))

        # примеры
        have = (await db.execute(
            select(WordExample.sentence).where(WordExample.word_id == word.id)
        )).scalars().all()
        have_set = {s.strip().lower() for s in have}
        order = len(have)
        for field in ("example1", "example2"):
            sent = rec.get(field, "").strip()
            if sent and sent.lower() not in have_set:
                db.add(WordExample(word_id=word.id, sentence=sent, sort_order=order))
                order += 1
                have_set.add(sent.lower())
        imported_items.append({"row": item["row"], "word_id": word.id,
                               "action": "created" if created and key == (norm, pos, level_id) else "updated"})

    await db.commit()
    report["applied"] = {"created": created, "updated": updated, "skipped": skipped,
                         "details": imported_items[:200]}
    return report
