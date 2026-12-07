from pathlib import Path
from app.core.config import settings


def get_media_dir() -> Path:
    """Возвращает абсолютный путь к папке медиа, создаёт её при необходимости."""
    p = Path(settings.media_root)
    if not p.is_absolute():
        # app/core/storage.py -> app/core -> app -> backend
        p = Path(__file__).resolve().parent.parent.parent / p
    p.mkdir(parents=True, exist_ok=True)
    return p