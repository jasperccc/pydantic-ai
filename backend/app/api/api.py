from fastapi import APIRouter

from app.api import (
    approvals,
    audit,
    auth,
    chat,
    conversations,
    evals,
    feedback,
    files,
    health,
    memory,
    notifications,
    projects,
    templates,
    usage,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(conversations.router)
api_router.include_router(chat.router)
api_router.include_router(files.router)
api_router.include_router(approvals.router)
api_router.include_router(audit.router)
api_router.include_router(notifications.router)
api_router.include_router(projects.router)
api_router.include_router(memory.router)
api_router.include_router(feedback.router)
api_router.include_router(evals.router)
api_router.include_router(usage.router)
api_router.include_router(templates.router)
