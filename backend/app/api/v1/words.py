from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.models import User
from app.schemas.words import DictionaryOut, WordCardOut
from app.services import words_service

router = APIRouter(tags=["words"])


@router.get("/words/{word_id}", response_model=WordCardOut)
async def get_word(word_id: int, db: AsyncSession = Depends(get_db)):
    """Получить карточку слова по ID. Требует авторизации (Сценарий 4)."""
    card = await words_service.get_word_card(db, word_id)
    if card is None:
        raise HTTPException(404, "Word not found")
    return card


@router.get("/dictionary", response_model=DictionaryOut)
async def dictionary(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    search: str | None = Query(None, max_length=100),
    level: str | None = Query(None, pattern="^[A-B][1-2]$"),                  # было regex
    category_slug: str | None = Query(None),
    status: str | None = Query(None, pattern="^(new|learning|learned|known|difficult|hidden)$"),  # было regex
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    sort: str = Query("word", pattern="^(word|added|status)$"),
):
    """Список слов пользователя (Сценарий 8)."""
    return await words_service.list_dictionary(
        db, user.id,
        page=page, page_size=page_size, search=search,
        level=level, category_slug=category_slug, status=status,
    )