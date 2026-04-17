import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.tokens import create_access_token
from app.history import HistoryService
from app.main import create_app
from app.models import Message
from tests.fakes import FakeTools
from tests.helpers import START, add_conversation, create_user, make_settings


def no_live(instruction: str):
    raise AssertionError("live session must not be created in history route tests")


def bearer(user) -> dict:
    settings = make_settings()
    token = create_access_token(user.id, user.display_name, settings.jwt_secret, 900, datetime.now(timezone.utc))
    return {"Authorization": f"Bearer {token}"}


def make_api(history: HistoryService) -> httpx.AsyncClient:
    app = create_app(make_settings(), FakeTools(), no_live, history=history)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


@pytest.fixture
async def api(session_factory):
    async with make_api(HistoryService(session_factory)) as client:
        yield client


async def test_requires_a_valid_token(api):
    for method, path in [
        ("GET", "/conversations"),
        ("GET", f"/conversations/{uuid.uuid4()}"),
        ("DELETE", f"/conversations/{uuid.uuid4()}"),
    ]:
        response = await api.request(method, path)
        assert response.status_code == 401, path
        assert response.json()["error"]["code"] == "invalid_token"


async def test_list_returns_my_conversations_newest_first(api, session_factory):
    me = await create_user(session_factory, "me@example.com")
    other = await create_user(session_factory, "other@example.com")
    old = await add_conversation(session_factory, me.id, START, title="Cũ")
    new = await add_conversation(session_factory, me.id, START + timedelta(hours=1), title="Mới")
    await add_conversation(session_factory, other.id, START + timedelta(hours=2), title="Của người khác")

    response = await api.get("/conversations", headers=bearer(me))

    assert response.status_code == 200
    items = response.json()["conversations"]
    assert [item["id"] for item in items] == [str(new), str(old)]
    assert items[0] == {
        "id": str(new),
        "title": "Mới",
        "started_at": (START + timedelta(hours=1)).isoformat(),
        "ended_at": None,
    }


async def test_list_pagination_uses_the_before_cursor(api, session_factory):
    me = await create_user(session_factory)
    ids = [await add_conversation(session_factory, me.id, START + timedelta(minutes=i)) for i in range(3)]

    first = (await api.get("/conversations", params={"limit": 2}, headers=bearer(me))).json()["conversations"]
    assert [item["id"] for item in first] == [str(ids[2]), str(ids[1])]

    second = (
        await api.get(
            "/conversations", params={"limit": 2, "before": first[-1]["started_at"]}, headers=bearer(me)
        )
    ).json()["conversations"]
    assert [item["id"] for item in second] == [str(ids[0])]


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 51}, {"limit": "abc"}, {"before": "khong-phai-ngay"}],
    ids=["zero", "too-big", "not-a-number", "bad-before"],
)
async def test_list_rejects_bad_parameters(api, session_factory, params):
    me = await create_user(session_factory)
    response = await api.get("/conversations", params=params, headers=bearer(me))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


async def test_detail_returns_messages_in_order(api, session_factory):
    me = await create_user(session_factory)
    conversation_id = await add_conversation(
        session_factory,
        me.id,
        START,
        messages=(("user", "Thủ đô là gì?"), ("bot", "Hà Nội.")),
        title="Thủ đô là gì?",
    )

    response = await api.get(f"/conversations/{conversation_id}", headers=bearer(me))

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(conversation_id)
    assert body["title"] == "Thủ đô là gì?"
    assert body["started_at"] == START.isoformat()
    assert [(m["role"], m["text"]) for m in body["messages"]] == [("user", "Thủ đô là gì?"), ("bot", "Hà Nội.")]
    assert "created_at" in body["messages"][0]


async def test_detail_of_someone_elses_or_unknown_conversation_is_404(api, session_factory):
    me = await create_user(session_factory, "me@example.com")
    other = await create_user(session_factory, "other@example.com")
    theirs = await add_conversation(session_factory, other.id, START)

    for target in (theirs, uuid.uuid4()):
        response = await api.get(f"/conversations/{target}", headers=bearer(me))
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_found"


async def test_detail_with_malformed_id_is_400(api, session_factory):
    me = await create_user(session_factory)
    response = await api.get("/conversations/khong-phai-uuid", headers=bearer(me))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


async def test_delete_removes_the_conversation_and_its_messages(api, session_factory):
    me = await create_user(session_factory)
    conversation_id = await add_conversation(session_factory, me.id, START)

    response = await api.delete(f"/conversations/{conversation_id}", headers=bearer(me))

    assert response.status_code == 204
    assert (await api.get(f"/conversations/{conversation_id}", headers=bearer(me))).status_code == 404
    async with session_factory() as session:
        assert (await session.execute(select(func.count()).select_from(Message))).scalar_one() == 0


async def test_cannot_delete_someone_elses_conversation(api, session_factory):
    me = await create_user(session_factory, "me@example.com")
    other = await create_user(session_factory, "other@example.com")
    theirs = await add_conversation(session_factory, other.id, START)

    response = await api.delete(f"/conversations/{theirs}", headers=bearer(me))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert (await api.get(f"/conversations/{theirs}", headers=bearer(other))).status_code == 200


async def test_database_failure_returns_503(session_factory):
    me = await create_user(session_factory)
    broken = async_sessionmaker(
        create_async_engine("postgresql+asyncpg://x:x@127.0.0.1:1/x"), expire_on_commit=False
    )
    async with make_api(HistoryService(broken)) as client:
        response = await client.get("/conversations", headers=bearer(me))
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"
