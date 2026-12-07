from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.core.storage import get_media_dir

from app.api.v1 import api_router
from app.core.config import settings

app = FastAPI(title=settings.app_name, version="0.1.0")
app.mount("/media", StaticFiles(directory=str(get_media_dir())), name="media")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_prefix)


@app.get("/healthz")
async def healthz():
    return {"status": "ok", "env": settings.environment}