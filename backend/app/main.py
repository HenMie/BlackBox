from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.config import get_settings
from app.constants import UserRole
from app.db import async_session
from app.exceptions import AppError
from app.models.user import User
from app.middleware import RequestContextMiddleware, request_id_var, _persist_error_inline

settings = get_settings()

app = FastAPI(title="BlackBox API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# RequestContextMiddleware registered AFTER CORS -> LIFO means it wraps outermost
app.add_middleware(RequestContextMiddleware)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Catch-all for unhandled exceptions. Deduplicates with middleware via error_logged flag."""
    if getattr(request.state, "error_logged", False):
        return JSONResponse(
            status_code=500,
            content={
                "detail": "Internal server error",
                "request_id": request_id_var.get(""),
            },
        )

    import traceback as _tb
    from app.constants import ErrorLevel, ErrorSource

    req_id = request_id_var.get("")
    await _persist_error_inline(
        level=ErrorLevel.ERROR,
        source=ErrorSource.BACKEND,
        message=str(exc),
        stack_trace=_tb.format_exc(),
        request_id=req_id,
        path=str(request.url.path),
        method=request.method,
        status_code=500,
        user_id=None,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )

    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "request_id": req_id,
        },
    )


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
