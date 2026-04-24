import json
import time
import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, suppress
from datetime import datetime, timezone

from fastapi import FastAPI, WebSocket
from qdrant_client import AsyncQdrantClient

from app.addressing import address_for
from app.auth.google import build_google_verifier
from app.auth.mailer import build_mailer
from app.auth.routes import install_error_handlers
from app.auth.routes import router as auth_router
from app.auth.service import AuthService
from app.auth.tokens import TokenError, authenticate_header
from app.config import Settings
from app.db import make_engine, make_session_factory
from app.embedding import GeminiEmbedder
from app.gemini_client import make_client
from app.history import HistoryService
from app.history_routes import router as history_router
from app.live import LiveSession, build_live_config, gemini_live_session
from app.logs import log_event, setup_logging
from app.memory import MemoryService, SessionMemoryTools
from app.prompts import build_system_prompt
from app.recorder import TranscriptRecorder
from app.retriever import KnowledgeRetriever, ToolRunner
from app.voice_bridge import MSG_UPSTREAM_CLOSED, error_event, run_bridge

LiveFactory = Callable[[str], AbstractAsyncContextManager[LiveSession]]

CLOSE_NORMAL = 1000
CLOSE_UNAUTHORIZED = 4401
CLOSE_BUSY = 4429
MSG_BUSY = "Máy chủ đang bận, vui lòng thử lại sau ít phút."


class SessionLimiter:
    def __init__(self, max_sessions: int) -> None:
        self._max = max_sessions
        self._active = 0

    def try_acquire(self) -> bool:
        if self._active >= self._max:
            return False
        self._active += 1
        return True

    def release(self) -> None:
        self._active = max(0, self._active - 1)


class WebSocketChannel:
    """AppChannel trên FastAPI WebSocket. Sau khi app ngắt kết nối, mọi lệnh gửi đều bị bỏ qua."""

    def __init__(self, ws: WebSocket) -> None:
        self._ws = ws
        self.closed = False

    async def receive(self) -> bytes | dict | None:
        if self.closed:
            return None
        message = await self._ws.receive()
        if message["type"] == "websocket.disconnect":
            self.closed = True
            return None
        if message.get("bytes") is not None:
            return message["bytes"]
        try:
            data = json.loads(message.get("text") or "")
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    async def send_audio(self, data: bytes) -> None:
        if self.closed:
            return
        try:
            await self._ws.send_bytes(data)
        except Exception:
            self.closed = True

    async def send_event(self, event: dict) -> None:
        if self.closed:
            return
        try:
            await self._ws.send_text(json.dumps(event, ensure_ascii=False))
        except Exception:
            self.closed = True


def session_config(settings: Settings, instruction: str):
    """Cấu hình phiên Gemini Live theo cấu hình ứng dụng (cờ tìm kiếm web)."""
    return build_live_config(settings.gemini_voice, instruction, web_search=settings.web_search_enabled)


def create_app(
    settings: Settings,
    tools: ToolRunner,
    live_factory: LiveFactory,
    auth_service: AuthService | None = None,
    history: HistoryService | None = None,
    memory: MemoryService | None = None,
) -> FastAPI:
    app = FastAPI(title="VietCuE Voicebot")
    app.state.settings = settings
    limiter = SessionLimiter(settings.max_sessions)
    install_error_handlers(app)
    if auth_service is not None:
        app.state.auth = auth_service
        app.include_router(auth_router)
    if history is not None:
        app.state.history = history
        app.include_router(history_router)

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    @app.websocket("/ws/voice")
    async def voice(ws: WebSocket) -> None:
        await ws.accept()
        try:
            claims = authenticate_header(ws.headers.get("authorization"), settings.jwt_secret)
        except TokenError:
            await ws.close(code=CLOSE_UNAUTHORIZED)
            return
        if not limiter.try_acquire():
            await ws.send_text(json.dumps(error_event("busy", MSG_BUSY), ensure_ascii=False))
            await ws.close(code=CLOSE_BUSY)
            return

        session_id = uuid.uuid4().hex[:12]
        channel = WebSocketChannel(ws)
        recorder = TranscriptRecorder(history, claims.user_id, session_id) if history is not None else None
        started = time.perf_counter()
        reason = "internal"
        try:
            if recorder is not None:
                await recorder.start()  # lỗi DB chỉ tắt việc ghi lịch sử, không ném
            items = []
            if memory is not None:
                try:
                    items = await memory.list_latest(claims.user_id)
                except Exception as exc:
                    log_event(
                        "memory_load_failed",
                        session_id=session_id,
                        error=type(exc).__name__,
                    )
            profile: dict = {}
            auth = getattr(app.state, "auth", None)
            if auth is not None:
                try:
                    profile = await auth.get_user(claims.user_id)
                except Exception as exc:
                    log_event("profile_load_failed", session_id=session_id, error=type(exc).__name__)
            address = address_for(
                profile.get("birth_year"), profile.get("gender"), datetime.now(timezone.utc).year
            )
            log_event(
                "session_start",
                session_id=session_id,
                user_id=str(claims.user_id),
                memory_count=len(items),
                address=f"{address.bot}/{address.user}",
                web_search=settings.web_search_enabled,
            )
            instruction = build_system_prompt(
                claims.name,
                [(m.id, m.content) for m in items],
                address,
                web_search=settings.web_search_enabled,
            )
            memory_runner = SessionMemoryTools(memory, claims.user_id, session_id) if memory is not None else None
            async with live_factory(instruction) as live:
                reason = (
                    await run_bridge(channel, live, tools, session_id, recorder, memory_runner)
                ).value
        except Exception as exc:
            reason = "upstream_closed"
            log_event("session_error", session_id=session_id, error=f"{type(exc).__name__}: {exc}")
            await channel.send_event(error_event("upstream_closed", MSG_UPSTREAM_CLOSED))
        finally:
            limiter.release()
            if recorder is not None:
                await recorder.close(reason)
            log_event(
                "session_end",
                session_id=session_id,
                reason=reason,
                duration_s=round(time.perf_counter() - started, 1),
            )
            if not channel.closed:
                with suppress(Exception):
                    await ws.close(code=CLOSE_NORMAL)

    return app


def build_production_app() -> FastAPI:
    """Entrypoint cho uvicorn: `uvicorn app.main:build_production_app --factory`."""
    setup_logging()
    settings = Settings()
    client = make_client(settings)
    retriever = KnowledgeRetriever(
        AsyncQdrantClient(url=settings.qdrant_url),
        GeminiEmbedder(client, settings.gemini_embed_model, settings.embed_dim),
        settings.collection,
        top_k=settings.top_k,
        score_threshold=settings.score_threshold,
        timeout_s=settings.search_timeout_s,
    )
    session_factory = make_session_factory(make_engine(settings.database_url))
    auth_service = AuthService(
        settings,
        session_factory,
        build_mailer(settings),
        build_google_verifier(settings),
    )
    live_factory = lambda instruction: gemini_live_session(  # noqa: E731
        client, settings.gemini_live_model, session_config(settings, instruction)
    )
    return create_app(
        settings,
        retriever,
        live_factory,
        auth_service=auth_service,
        history=HistoryService(session_factory),
        memory=MemoryService(session_factory),
    )
