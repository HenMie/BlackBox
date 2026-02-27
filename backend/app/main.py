from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.config import get_settings
from app.constants import UserRole
from app.db import async_session
from app.exceptions import AppError
from app.models.user import User
from app.routers import admin, admin_model_presets, auth, backup, calendar, characters, chat_import, conversations, diary, media, memory, model_config, model_presets, moments, prompt_schemes, prompts, providers, stickers, token_usage, user_profiles
from app.taskiq_broker import broker

settings = get_settings()

app = FastAPI(title="BlackBox API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(admin_model_presets.router)
app.include_router(backup.router)
app.include_router(calendar.router)
app.include_router(characters.router)
app.include_router(chat_import.router)
app.include_router(conversations.router)
app.include_router(diary.router)
app.include_router(media.router)
app.include_router(memory.router)
app.include_router(moments.router)
app.include_router(providers.router)
app.include_router(stickers.router)
app.include_router(model_config.router)
app.include_router(model_presets.router)
app.include_router(prompt_schemes.router)
app.include_router(prompts.router)
app.include_router(token_usage.router)
app.include_router(user_profiles.router)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.on_event("startup")
async def ensure_admin():
    """Promote user with ADMIN_EMAIL to admin role on startup (idempotent)."""
    admin_email = settings.ADMIN_EMAIL
    if not admin_email:
        return
    async with async_session() as db:
        result = await db.execute(
            select(User).where(User.email == admin_email.lower())
        )
        user = result.scalar_one_or_none()
        if user and user.role != UserRole.ADMIN:
            user.role = UserRole.ADMIN
            await db.commit()


@app.on_event("startup")
async def startup_broker():
    """Initialize TaskIQ broker connection pool in the server event loop."""
    await broker.startup()


@app.on_event("shutdown")
async def shutdown_broker():
    """Gracefully close TaskIQ broker connections."""
    await broker.shutdown()

