import logging
import traceback
import uuid
from contextvars import ContextVar

from app.constants import ErrorLevel, ErrorSource
from app.db import async_session

logger = logging.getLogger(__name__)

request_id_var: ContextVar[str] = ContextVar("request_id", default="")


class RequestContextMiddleware:
    """Pure ASGI middleware: X-Request-ID + SSE-aware catch-all error capture."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        req_id = None
        for header_name, header_value in scope.get("headers", []):
            if header_name == b"x-request-id":
                req_id = header_value.decode("latin-1")
                break
        if not req_id:
            req_id = str(uuid.uuid4())

        token = request_id_var.set(req_id)

        response_started = False

        async def send_wrapper(message):
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
                headers = list(message.get("headers", []))
                headers.append((b"x-request-id", req_id.encode("latin-1")))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception as exc:
            path = scope.get("path", "")
            method = scope.get("method", "")
            ip = _extract_client_ip(scope)
            user_agent = _extract_header(scope, b"user-agent")
            user_id = _extract_user_id_from_auth(scope)

            await _persist_error_inline(
                level=ErrorLevel.ERROR,
                source=ErrorSource.BACKEND,
                message=str(exc),
                stack_trace=traceback.format_exc(),
                request_id=req_id,
                path=path,
                method=method,
                status_code=500,
                user_id=user_id,
                ip_address=ip,
                user_agent=user_agent,
            )

            scope.setdefault("state", {})["error_logged"] = True

            if not response_started:
                import json
                body = json.dumps({
                    "detail": "Internal server error",
                    "request_id": req_id,
                }).encode("utf-8")
                await send({
                    "type": "http.response.start",
                    "status": 500,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"x-request-id", req_id.encode("latin-1")),
                    ],
                })
                await send({
                    "type": "http.response.body",
                    "body": body,
                })
            else:
                logger.error(
                    "Mid-stream exception (headers already sent, "
                    "cannot return 500): %s [request_id=%s, path=%s]",
                    exc, req_id, path,
                )
                try:
                    await send({
                        "type": "http.response.body",
                        "body": b"",
                    })
                except Exception:
                    pass
        finally:
            request_id_var.reset(token)


async def _persist_error_inline(*, level, source, message, stack_trace,
                                 request_id, path, method, status_code,
                                 user_id, ip_address, user_agent):
    try:
        from app.models.error_log import ErrorLog
        async with async_session() as db:
            db.add(ErrorLog(
                level=level,
                source=source,
                message=message[:2000],
                stack_trace=stack_trace[:10000] if stack_trace else None,
                request_id=request_id,
                path=path[:500] if path else None,
                method=method,
                status_code=status_code,
                user_id=user_id,
                ip_address=ip_address,
                user_agent=user_agent[:500] if user_agent else None,
            ))
            await db.commit()
    except Exception as db_exc:
        logger.error(
            "Failed to persist error log to DB: %s | Original error: %s",
            db_exc, message,
        )


def _extract_client_ip(scope) -> str | None:
    client = scope.get("client")
    return client[0] if client else None


def _extract_header(scope, name: bytes) -> str | None:
    for k, v in scope.get("headers", []):
        if k == name:
            return v.decode("latin-1", errors="replace")
    return None


def _extract_user_id_from_auth(scope) -> "uuid.UUID | None":
    auth_header = _extract_header(scope, b"authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None
    try:
        import base64, json as _json
        token = auth_header[7:]
        payload_b64 = token.split(".")[1]
        payload_b64 += "=" * (-len(payload_b64) % 4)
        payload = _json.loads(base64.urlsafe_b64decode(payload_b64))
        sub = payload.get("sub")
        return uuid.UUID(sub) if sub else None
    except Exception:
        return None
