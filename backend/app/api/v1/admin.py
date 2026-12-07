import os
import aiofiles
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.core.database import get_db
from app.core.storage import get_media_dir
from app.models.models import User, WordExample
from app.schemas.admin import (
    WordCreate, WordUpdate, ExampleCreate, ExampleUpdate,
    WordAdminOut, ExampleAdminOut, PaginatedWords,
)
from app.services import admin_service

router = APIRouter(prefix="/admin", tags=["admin"])

ALLOWED_IMAGES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_AUDIO = {"audio/mpeg", "audio/mp3", "audio/wav", "audio/ogg"}


# ---------- Слова ----------

@router.post("/words", response_model=WordAdminOut, status_code=201)
async def create_word(
    data: WordCreate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await admin_service.create_word(db, data)


@router.get("/words", response_model=PaginatedWords)
async def list_words(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    search: str | None = Query(None, max_length=100),
    level_id: int | None = None,
    category_id: int | None = None,
    status: str | None = Query(None, pattern="^(draft|published)$"),   # было regex
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    words, total = await admin_service.list_words(
        db, page=page, page_size=page_size, search=search,
        level_id=level_id, category_id=category_id, status=status,
    )
    return PaginatedWords(
        items=[WordAdminOut.model_validate(w) for w in words],
        total=total, page=page, page_size=page_size,
    )


@router.get("/words/{word_id}", response_model=WordAdminOut)
async def get_word(
    word_id: int,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    word = await admin_service.get_word(db, word_id)
    if word is None:
        raise HTTPException(404, "Word not found")
    return word


@router.put("/words/{word_id}", response_model=WordAdminOut)
async def update_word(
    word_id: int,
    data: WordUpdate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    word = await admin_service.get_word(db, word_id)
    if word is None:
        raise HTTPException(404, "Word not found")
    return await admin_service.update_word(db, word, data)


@router.delete("/words/{word_id}", status_code=204)
async def delete_word(
    word_id: int,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    word = await admin_service.get_word(db, word_id)
    if word is None:
        raise HTTPException(404, "Word not found")
    await admin_service.delete_word(db, word)


# ---------- Примеры ----------

@router.post("/words/{word_id}/examples", response_model=ExampleAdminOut, status_code=201)
async def create_example(
    word_id: int,
    data: ExampleCreate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    word = await admin_service.get_word(db, word_id)
    if word is None:
        raise HTTPException(404, "Word not found")
    return await admin_service.create_example(db, word_id, data)


@router.put("/words/{word_id}/examples/{example_id}", response_model=ExampleAdminOut)
async def update_example(
    word_id: int,
    example_id: int,
    data: ExampleUpdate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    example = await admin_service.get_example(db, example_id)
    if example is None or example.word_id != word_id:
        raise HTTPException(404, "Example not found")
    return await admin_service.update_example(db, example, data)


@router.delete("/words/{word_id}/examples/{example_id}", status_code=204)
async def delete_example(
    word_id: int,
    example_id: int,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    example = await admin_service.get_example(db, example_id)
    if example is None or example.word_id != word_id:
        raise HTTPException(404, "Example not found")
    await admin_service.delete_example(db, example)


# ---------- Загрузка медиа ----------

async def _save_upload(file: UploadFile, subdir: str, word_id: int) -> str:
    media = get_media_dir() / subdir
    media.mkdir(parents=True, exist_ok=True)
    safe_name = f"{word_id}_{file.filename}"
    path = media / safe_name
    async with aiofiles.open(path, "wb") as f:
        await f.write(await file.read())
    return f"/media/{subdir}/{safe_name}"


@router.post("/words/{word_id}/upload-image")
async def upload_image(
    word_id: int,
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    word = await admin_service.get_word(db, word_id)
    if word is None:
        raise HTTPException(404, "Word not found")
    if file.content_type not in ALLOWED_IMAGES:
        raise HTTPException(400, "Allowed: JPEG, PNG, WebP")
    url = await _save_upload(file, "images", word_id)
    word.image_url = url
    await db.commit()
    return {"image_url": url}


@router.post("/words/{word_id}/upload-audio")
async def upload_audio(
    word_id: int,
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    word = await admin_service.get_word(db, word_id)
    if word is None:
        raise HTTPException(404, "Word not found")
    if file.content_type not in ALLOWED_AUDIO:
        raise HTTPException(400, "Allowed: MP3, WAV, OGG")
    url = await _save_upload(file, "audio", word_id)
    word.audio_dict_url = url
    await db.commit()
    return {"audio_dict_url": url}