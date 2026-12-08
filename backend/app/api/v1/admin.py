import os
import aiofiles
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.core.config import settings
from app.core.database import get_db
from app.core.storage import get_media_dir
from app.models.models import (
    User, Word, WordExample, Level, Category, WordCategory, AlgorithmSettings,
)
from app.schemas.admin import (
    WordCreate, WordUpdate, ExampleCreate, ExampleUpdate,
    WordAdminOut, ExampleAdminOut, PaginatedWords,
)
from app.services import admin_service

router = APIRouter(prefix="/admin", tags=["admin"])

ALLOWED_IMAGES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_AUDIO = {"audio/mpeg", "audio/mp3", "audio/wav", "audio/ogg"}


class InvitationCreateIn(BaseModel):
    email: EmailStr
    role: str = "student"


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
    hard: bool = Query(False, description="Полное удаление; по умолчанию — архивирование (ТЗ п.10)"),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    word = await admin_service.get_word(db, word_id)
    if word is None:
        raise HTTPException(404, "Word not found")
    if hard:
        await admin_service.delete_word(db, word)
    else:
        await admin_service.archive_word(db, word)


# ---------- Пользователи и приглашения (ТЗ п. 2, 10) ----------

class UserCreateIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: str = "student"


class UserStatusIn(BaseModel):
    status: str  # active / blocked


@router.get("/users")
async def list_users(
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    users = (await db.execute(select(User).order_by(User.created_at.desc()))).scalars().all()
    return [
        {
            "id": u.id, "email": u.email, "role": u.role, "status": u.status,
            "is_verified": u.is_verified,
            "created_at": u.created_at.isoformat() if u.created_at else None,
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
        }
        for u in users
    ]


@router.post("/users", status_code=201)
async def create_user(
    body: UserCreateIn,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Прямое создание пользователя администратором (ТЗ п.2)."""
    from app.core import security as sec
    email = body.email.lower()
    if await db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "Email already registered")
    user = User(
        email=email,
        password_hash=sec.hash_password(body.password),
        role=body.role if body.role in ("student", "admin") else "student",
        is_verified=True,  # создан админом — подтверждение e-mail не требуется
    )
    db.add(user)
    await db.commit()
    return {"id": user.id, "email": user.email, "role": user.role}


@router.patch("/users/{user_id}/status")
async def set_user_status(
    user_id: int,
    body: UserStatusIn,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Блокировка/разблокировка пользователя (ТЗ п.10)."""
    if body.status not in ("active", "blocked"):
        raise HTTPException(400, "status must be active|blocked")
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    if user.id == admin.id:
        raise HTTPException(400, "Cannot block yourself")
    user.status = body.status
    await db.commit()
    return {"id": user.id, "status": user.status}


@router.post("/invitations", status_code=201)
async def create_invitation(
    body: InvitationCreateIn,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from app.services import invitation_service
    email = body.email.lower()
    if await db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "User with this email already exists")
    inv, token = await invitation_service.create_invitation(db, admin.id, email)
    resp = {"id": inv.id, "email": inv.email, "expires_at": inv.expires_at.isoformat()}
    if settings.environment == "local":
        resp["debug_invite_link"] = f"{settings.frontend_url}/register?invite={token}"
        resp["debug_token"] = token
    return resp


@router.get("/invitations")
async def get_invitations(
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from app.services import invitation_service
    items = await invitation_service.list_invitations(db)
    return [
        {
            "id": i.id, "email": i.email,
            "expires_at": i.expires_at.isoformat(),
            "used_at": i.used_at.isoformat() if i.used_at else None,
            "created_at": i.created_at.isoformat() if i.created_at else None,
        }
        for i in items
    ]


# ---------- Уровни и категории (CRUD, ТЗ п.10) ----------

class LevelIn(BaseModel):
    code: str = Field(min_length=2, max_length=4)
    order: int | None = None


@router.get("/levels")
async def list_levels(admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Level).order_by(Level.order))).scalars().all()
    return [{"id": l.id, "code": l.code, "order": l.order} for l in rows]


@router.post("/levels", status_code=201)
async def create_level(body: LevelIn, admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    if await db.scalar(select(Level.id).where(Level.code == body.code.upper())):
        raise HTTPException(409, "Level exists")
    max_order = (await db.execute(select(func.max(Level.order)))).scalar_one_or_none() or 0
    lvl = Level(code=body.code.upper(), order=body.order if body.order is not None else max_order + 1)
    db.add(lvl)
    await db.commit()
    return {"id": lvl.id, "code": lvl.code, "order": lvl.order}


@router.delete("/levels/{level_id}", status_code=204)
async def delete_level(level_id: int, admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    lvl = await db.get(Level, level_id)
    if lvl is None:
        raise HTTPException(404, "Level not found")
    used = (await db.execute(
        select(func.count()).select_from(Word).where(Word.level_id == level_id)
    )).scalar_one()
    if used:
        raise HTTPException(400, "Level has words; reassign or archive them first")
    await db.delete(lvl)
    await db.commit()


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None


@router.get("/categories")
async def list_categories(admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Category).order_by(Category.name))).scalars().all()
    return [{"id": c.id, "name": c.name, "slug": c.slug, "description": c.description} for c in rows]


@router.post("/categories", status_code=201)
async def create_category(body: CategoryIn, admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    slug = body.name.strip().lower().replace(" ", "-")[:140]
    if await db.scalar(select(Category.id).where(Category.slug == slug)):
        raise HTTPException(409, "Category exists")
    cat = Category(name=body.name.strip(), slug=slug, description=body.description)
    db.add(cat)
    await db.commit()
    return {"id": cat.id, "name": cat.name, "slug": cat.slug}


@router.put("/categories/{category_id}")
async def update_category(category_id: int, body: CategoryIn,
                          admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    cat = await db.get(Category, category_id)
    if cat is None:
        raise HTTPException(404, "Category not found")
    cat.name = body.name.strip()
    cat.description = body.description
    await db.commit()
    return {"id": cat.id, "name": cat.name, "slug": cat.slug, "description": cat.description}


@router.delete("/categories/{category_id}", status_code=204)
async def delete_category(category_id: int, admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    cat = await db.get(Category, category_id)
    if cat is None:
        raise HTTPException(404, "Category not found")
    linked = (await db.execute(
        select(func.count()).select_from(WordCategory).where(WordCategory.category_id == category_id)
    )).scalar_one()
    if linked:
        raise HTTPException(400, "Category is used by words; unlink first")
    await db.delete(cat)
    await db.commit()


# ---------- Параметры алгоритма (ТЗ п. 6, 10) ----------

@router.get("/algorithm-settings")
async def get_algo_settings(admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    from app.services.algorithm_config import get_algorithm_settings
    return await get_algorithm_settings(db)


class AlgoSettingsIn(BaseModel):
    stage_intervals_min: dict[str, int] | None = None
    failure_transitions: dict[str, int] | None = None
    monthly_sampling: dict | None = None
    daily_limits: dict | None = None
    marked_known_days: int | None = Field(None, ge=1, le=365)
    expansion_policy: str | None = None


@router.put("/algorithm-settings")
async def update_algo_settings(body: AlgoSettingsIn,
                               admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    row = (await db.execute(
        select(AlgorithmSettings).where(AlgorithmSettings.id == 1)
    )).scalar_one_or_none()
    if row is None:
        row = AlgorithmSettings(id=1)
        db.add(row)
    data = body.model_dump(exclude_unset=True)
    for field in ("stage_intervals_min", "failure_transitions", "monthly_sampling", "daily_limits"):
        if data.get(field) is not None:
            setattr(row, field, data[field])
    if data.get("marked_known_days") is not None:
        row.marked_known_days = data["marked_known_days"]
    if data.get("expansion_policy") in ("next", "prev", "mixed", "stop"):
        row.expansion_policy = data["expansion_policy"]
    row.version = (row.version or 1) + 1
    row.updated_by = admin.id
    await db.commit()
    from app.services.algorithm_config import get_algorithm_settings
    return await get_algorithm_settings(db)


# ---------- Импорт CSV/XLSX с предпросмотром (ТЗ п. 3.4) ----------

@router.post("/import/preview")
async def import_preview(
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from app.services import import_service
    content = await file.read()
    return await import_service.preview(db, content, filename=file.filename or "")


@router.post("/import/apply")
async def import_apply(
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Частичный импорт корректных строк; ошибки не откатывают корректные записи."""
    from app.services import import_service
    content = await file.read()
    report = await import_service.apply(db, content, filename=file.filename or "")
    return report


@router.get("/export/words")
async def export_words(admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    """Экспорт общей базы слов в CSV (ТЗ п.10)."""
    import csv, io
    from fastapi.responses import StreamingResponse
    rows = (await db.execute(
        select(Word, Level.code).join(Level, Level.id == Word.level_id)
        .order_by(Word.id)
    )).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "word", "part_of_speech", "level", "transcription",
                     "description", "categories", "image_url", "audio_dict_url", "status"])
    for word, level_code in rows:
        cats = ";".join(c.name for c in word.categories) or (word.category.name if word.category else "")
        writer.writerow([word.id, word.word, word.part_of_speech, level_code,
                         word.transcription or "", word.description, cats,
                         word.image_url or "", word.audio_dict_url or "", word.status])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=words_export.csv"})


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