from pydantic import BaseModel, Field


class UserUpdateRequest(BaseModel):
    main_level_code: str | None = Field(default=None, pattern="^[A-B][1-2]$")
    expansion_policy: str | None = Field(default=None, pattern="^(next|prev|mixed|stop)$")
    session_size: int | None = Field(default=None, ge=5, le=10)