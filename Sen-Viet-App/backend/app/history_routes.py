import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Query, Request, Response

from app.auth.errors import AuthError
from app.auth.tokens import TokenError, authenticate_header
from app.history import HistoryService

router = APIRouter()


def _history(request: Request) -> HistoryService:
    return request.app.state.history


def _user_id(request: Request) -> uuid.UUID:
    try:
        claims = authenticate_header(request.headers.get("authorization"), request.app.state.settings.jwt_secret)
    except TokenError as exc:
        raise AuthError("invalid_token") from exc
    return claims.user_id


def _parse_before(value: str | None) -> datetime | None:
    """`before` là started_at (ISO 8601) của dòng cuối trang trước. Client phải mã hoá URL (dấu + của múi giờ)."""
    if value is None:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise AuthError("invalid_request") from exc
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)


@router.get("/conversations")
async def list_conversations(
    request: Request,
    limit: int = Query(20, ge=1, le=50),
    before: str | None = None,
) -> dict:
    user_id = _user_id(request)
    items = await _history(request).list_conversations(user_id, limit=limit, before=_parse_before(before))
    return {"conversations": items}


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: uuid.UUID, request: Request) -> dict:
    user_id = _user_id(request)
    detail = await _history(request).get_conversation(user_id, conversation_id)
    if detail is None:
        raise AuthError("not_found")
    return detail


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: uuid.UUID, request: Request) -> Response:
    user_id = _user_id(request)
    if not await _history(request).delete_conversation(user_id, conversation_id):
        raise AuthError("not_found")
    return Response(status_code=204)
