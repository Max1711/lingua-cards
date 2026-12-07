from datetime import datetime, timezone


def utcnow() -> datetime:
    """
    Возвращает текущее UTC-время как naive datetime (без tzinfo).
    
    Это нужно, потому что колонки в БД имеют тип TIMESTAMP (without time zone).
    Использование datetime.now(timezone.utc) напрямую вызывает ошибку asyncpg,
    а datetime.utcnow() устарел и выдаёт DeprecationWarning.
    Этот хеллер решает обе проблемы.
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)