from fastapi import APIRouter

from app.api import approvals, audit, auth, chat, conversations, files, health

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(conversations.router)
api_router.include_router(chat.router)
api_router.include_router(files.router)
api_router.include_router(approvals.router)
api_router.include_router(audit.router)
