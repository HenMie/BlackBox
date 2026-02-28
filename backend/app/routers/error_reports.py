from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.user import User
from app.schemas.error_log import ErrorReportCreate
from app.services.error_log import report_error
from app.constants import ErrorSource
from app.middleware import request_id_var

router = APIRouter(prefix="/api/v1/error-reports", tags=["error-reports"])


@router.post("", status_code=201)
async def create_error_report(
    body: ErrorReportCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await report_error(
        db,
        level=body.level,
        source=ErrorSource.FRONTEND,
        message=body.message,
        stack_trace=body.stack_trace,
        request_id=request_id_var.get(""),
        path=body.path,
        method=None,
        status_code=None,
        user_id=user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        context=body.context,
    )
    return {"status": "reported"}
