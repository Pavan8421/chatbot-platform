from fastapi import APIRouter

from app.api.endpoints import (
    auth,
    chat,
    conversation_files,
    conversations,
    health,
    messages,
    project_files,
    projects,
    prompts,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(prompts.router)
api_router.include_router(project_files.router)
api_router.include_router(conversation_files.router)
api_router.include_router(conversations.project_conversations_router)
api_router.include_router(conversations.conversations_router)
api_router.include_router(messages.router)
api_router.include_router(chat.router)
api_router.include_router(projects.router)
