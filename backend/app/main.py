from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.exceptions import AppError
from app.routers import auth, backup, calendar, characters, conversations, diary, media, memory, model_config, model_presets, moments, prompt_schemes, prompts, providers, stickers, token_usage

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
app.include_router(backup.router)
app.include_router(calendar.router)
app.include_router(characters.router)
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


@app.get("/health")
async def health():
    return {"status": "ok"}
