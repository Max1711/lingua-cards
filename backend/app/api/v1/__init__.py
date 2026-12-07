from fastapi import APIRouter
from app.api.v1 import account, admin, auth, dictionary, push, sessions, stats, tests, users, words

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(words.router)
api_router.include_router(dictionary.router)
api_router.include_router(sessions.router)
api_router.include_router(tests.router)
api_router.include_router(push.router)
api_router.include_router(admin.router)
api_router.include_router(stats.router)
api_router.include_router(account.router)