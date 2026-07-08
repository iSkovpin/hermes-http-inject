"""HTTP message-injection platform adapter for Hermes Agent.

Out-of-core replacement for the previously in-core ``POST /api/messages``
endpoint.  Receives an authenticated HTTP POST and injects a synthetic
``MessageEvent`` into the *live gateway pipeline* of a target platform
(default: Telegram), so the message is processed exactly like a real inbound
message — commands, session selection (multi-user via
``gateway.session.build_session_key``), tool approvals and reply delivery all
behave identically.

Why a plugin platform (zero core patch):
  * ``PluginContext.register_platform`` registers a runtime platform; the
    ``Platform`` enum resolves the new name dynamically via ``_missing_`` for
    ``platform_registry``-registered plugins, so no core enum edit is needed.
  * The adapter reaches the live gateway through ``_gateway_runner_ref()`` and
    injects via the target adapter's ``handle_message`` — the same public
    plumbing the bundled in-core API server used.

Config / env:
  * ``API_SERVER_KEY``            — Bearer token (reused; same as core API server).
  * ``HTTP_INJECT_HOST``         — listen host (default 127.0.0.1).
  * ``HTTP_INJECT_PORT``         — listen port (default 8643).
  * ``API_SERVER_MESSAGES_RATE_LIMIT_PER_MINUTE`` — optional per-minute cap (0 = off).
  * ``HTTP_INJECT_MAX_BODY_BYTES`` — max inject request body in bytes (default 262144 = 256 KiB).

Put a reverse proxy (nginx) in front for public HTTPS, e.g. ``/api/messages`` →
``127.0.0.1:8643/api/messages`` (see ``docs/NGINX.md``).

``aiohttp`` is imported lazily (inside ``connect()`` and the request handler) and
gated by ``check_requirements()`` so that plugin *discovery* never fails on a lean
Hermes install without the ``messaging`` extra — the platform simply stays
unavailable with a clear log instead of raising at import time.
"""

from __future__ import annotations

import collections
import hmac
import logging
import os
import re
import time
from typing import Any, Dict, Optional

from gateway.platforms.base import (
    BasePlatformAdapter,
    MessageEvent,
    MessageType,
    SendResult,
)
from gateway.config import Platform
from gateway.session import SessionSource

logger = logging.getLogger(__name__)

PLATFORM_NAME = "http_inject"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8643
DEFAULT_MAX_BODY_BYTES = 256 * 1024  # 256 KiB
INJECT_ROUTE = "/api/messages"


def _err(message: str, *, code: Optional[str] = None, param: Optional[str] = None,
         status: int = 400) -> "web.Response":
    """OpenAI-style JSON error, matching the core API server shape."""
    from aiohttp import web
    body: Dict[str, Any] = {"error": {"message": message, "type": "invalid_request_error"}}
    if code:
        body["error"]["code"] = code
    if param:
        body["error"]["param"] = param
    return web.json_response(body, status=status)


def _is_loopback(host: str) -> bool:
    """True for hosts that keep the inject endpoint off the public network."""
    return host in {"::1", "localhost"} or host.startswith("127.")


def _env_int(*candidates: object, default: int) -> int:
    """First truthy candidate coerced to int; ``default`` on None/empty/garbage.

    Mirrors the ``os.getenv(...) or extra.get(...) or DEFAULT`` precedence used
    for the other integer settings, but keeps it pure so it is unit-testable.
    """
    for candidate in candidates:
        if candidate:
            try:
                return int(candidate)
            except (TypeError, ValueError):
                return default
    return default


def _default_injected_user_id(platform: Platform, chat_id: str) -> str:
    """Best-effort user identity for synthetic gateway injections.

    For Telegram DMs the chat id is normally the user id, and
    ``TELEGRAM_ALLOWED_USERS`` commonly carries the owner id, so prefer a
    configured allowed user before falling back to the target chat.
    """
    if platform == Platform.TELEGRAM:
        raw_allowed = os.getenv("TELEGRAM_ALLOWED_USERS", "")
        for token in re.split(r"[,;\s]+", raw_allowed):
            token = token.strip()
            if token:
                return token
    return str(chat_id)


class HttpInjectAdapter(BasePlatformAdapter):
    """Ingress-only platform adapter that injects HTTP messages into the gateway."""

    def __init__(self, config, **kwargs):
        platform = Platform(PLATFORM_NAME)
        super().__init__(config=config, platform=platform)

        extra = getattr(config, "extra", {}) or {}
        self._host = os.getenv("HTTP_INJECT_HOST") or extra.get("host") or DEFAULT_HOST
        try:
            self._port = int(os.getenv("HTTP_INJECT_PORT") or extra.get("port") or DEFAULT_PORT)
        except (TypeError, ValueError):
            self._port = DEFAULT_PORT

        self._api_key = os.getenv("API_SERVER_KEY") or ""
        try:
            self._rate_limit_per_min = int(
                os.getenv("API_SERVER_MESSAGES_RATE_LIMIT_PER_MINUTE") or 0
            )
        except (TypeError, ValueError):
            self._rate_limit_per_min = 0
        self._rl_hits: "collections.deque[float]" = collections.deque()

        self._max_body_bytes = _env_int(
            os.getenv("HTTP_INJECT_MAX_BODY_BYTES"),
            extra.get("max_body_bytes"),
            default=DEFAULT_MAX_BODY_BYTES,
        )

        self._app_runner: "Optional[web.AppRunner]" = None
        self._site: "Optional[web.TCPSite]" = None

    # -- lifecycle ---------------------------------------------------------

    async def connect(self, *, is_reconnect: bool = False) -> bool:
        if not self._api_key and not _is_loopback(self._host):
            logger.error(
                "http_inject refusing to start: API_SERVER_KEY is empty and host %s "
                "is not loopback — this would expose an UNAUTHENTICATED inject endpoint. "
                "Set API_SERVER_KEY or bind to 127.0.0.1.", self._host,
            )
            self._running = False
            return False
        if not self._api_key:
            logger.warning(
                "http_inject: API_SERVER_KEY is empty — the inject endpoint is "
                "UNAUTHENTICATED (loopback bind %s only).", self._host,
            )
        from aiohttp import web
        try:
            app = web.Application(client_max_size=self._max_body_bytes)
            app.router.add_post(INJECT_ROUTE, self._handle_inbound_message)
            self._app_runner = web.AppRunner(app)
            await self._app_runner.setup()
            self._site = web.TCPSite(self._app_runner, self._host, self._port)
            await self._site.start()
            self._running = True
            logger.info(
                "http_inject listening on http://%s:%d%s", self._host, self._port, INJECT_ROUTE
            )
            return True
        except Exception as exc:  # pragma: no cover - startup failure path
            logger.error("http_inject failed to start: %s", exc, exc_info=True)
            self._running = False
            return False

    async def disconnect(self) -> None:
        self._running = False
        try:
            if self._site is not None:
                await self._site.stop()
            if self._app_runner is not None:
                await self._app_runner.cleanup()
        finally:
            self._site = None
            self._app_runner = None

    # -- ingress-only: no outbound surface ---------------------------------

    async def send(self, chat_id: str, content: str, reply_to: Optional[str] = None,
                   metadata: Optional[Dict[str, Any]] = None) -> SendResult:
        return SendResult(
            success=False,
            error="http_inject is ingress-only; it cannot deliver outbound messages",
        )

    async def get_chat_info(self, chat_id: str) -> Dict[str, Any]:
        return {"name": str(chat_id), "type": "dm"}

    # -- auth + rate limit -------------------------------------------------

    def _check_auth(self, request: "web.Request") -> Optional["web.Response"]:
        from aiohttp import web
        # No key configured ⇒ open (mirrors core API server test/unwired branch).
        if not self._api_key:
            return None
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
            if hmac.compare_digest(token, self._api_key):
                return None
        logger.warning("http_inject rejected invalid API key")
        return web.json_response(
            {"error": {"message": "Invalid API key", "type": "invalid_request_error",
                       "code": "invalid_api_key"}},
            status=401,
        )

    def _rate_limited(self) -> bool:
        if self._rate_limit_per_min <= 0:
            return False
        now = time.monotonic()
        cutoff = now - 60.0
        while self._rl_hits and self._rl_hits[0] < cutoff:
            self._rl_hits.popleft()
        if len(self._rl_hits) >= self._rate_limit_per_min:
            return True
        self._rl_hits.append(now)
        return False

    # -- inject handler ----------------------------------------------------

    async def _handle_inbound_message(self, request: "web.Request") -> "web.Response":
        """Inject a user-style message into a live gateway chat.

        Body (JSON): ``text`` (required). Optional:
        ``platform`` (default telegram), ``chat_id`` (default platform home
        channel), ``thread_id``/``message_thread_id``, ``chat_type``,
        ``user_id``, ``user_name``, ``chat_name``, ``publish`` (default true),
        ``internal`` (default false).
        """
        from aiohttp import web
        auth_error = self._check_auth(request)
        if auth_error:
            return auth_error
        if self._rate_limited():
            return _err("Rate limit exceeded", code="rate_limited", status=429)

        try:
            body = await request.json()
        except Exception:
            return _err("Invalid JSON in request body")
        if not isinstance(body, dict):
            return _err("Request body must be a JSON object")

        text = body.get("text")
        if not isinstance(text, str) or not text.strip():
            return _err("Missing or invalid 'text' field", param="text",
                        code="missing_text")
        text = text.strip()

        platform_name = str(body.get("platform") or "telegram").strip().lower()
        try:
            target_platform = Platform(platform_name)
        except Exception:
            return _err(f"Unsupported platform: {platform_name}", param="platform",
                        code="unsupported_platform")

        try:
            from gateway.run import _gateway_runner_ref
            runner = _gateway_runner_ref()
        except Exception:
            runner = None
        if runner is None:
            return _err("No active gateway runner", code="gateway_unavailable", status=503)

        adapter = getattr(runner, "adapters", {}).get(target_platform)
        if adapter is None or not getattr(adapter, "is_connected", False):
            return _err(f"Platform is not connected: {target_platform.value}",
                        code="platform_unavailable", status=503)

        home = None
        try:
            home = runner.config.get_home_channel(target_platform)
        except Exception:
            home = None
        chat_id = body.get("chat_id") or (home.chat_id if home else None)
        if chat_id is None or str(chat_id).strip() == "":
            return _err("Missing 'chat_id' and no home channel configured",
                        param="chat_id", code="missing_chat_id")
        chat_id = str(chat_id).strip()

        thread_id = body.get("thread_id", body.get("message_thread_id"))
        thread_id = str(thread_id).strip() if thread_id is not None and str(thread_id).strip() else None
        metadata = {"thread_id": thread_id} if thread_id else None

        publish = body.get("publish", True)
        publish = publish if isinstance(publish, bool) else \
            str(publish).strip().lower() not in {"0", "false", "no", "off"}
        published_message_id = None
        if publish:
            try:
                send_result = await adapter.send(chat_id, text, metadata=metadata)
            except Exception as exc:
                logger.error("http_inject publish raised: %s", exc, exc_info=True)
                return _err("Failed to publish message (see server logs)",
                            code="publish_failed", status=502)
            if not send_result.success:
                return _err(
                    f"Failed to publish message: {send_result.error or 'unknown error'}",
                    code="publish_failed", status=502,
                )
            published_message_id = send_result.message_id

        # Multi-user: identity flows from the payload into the synthetic source,
        # so gateway.session.build_session_key isolates per user/chat.
        user_id = body.get("user_id") or _default_injected_user_id(target_platform, chat_id)
        user_name = body.get("user_name") or "API injection"
        chat_name = body.get("chat_name") or (home.name if home else None)
        chat_type = str(body.get("chat_type") or "dm").strip().lower() or "dm"

        source = SessionSource(
            platform=target_platform,
            chat_id=chat_id,
            chat_name=chat_name,
            chat_type=chat_type,
            user_id=str(user_id) if user_id is not None else None,
            user_name=str(user_name) if user_name is not None else None,
            thread_id=thread_id,
            message_id=published_message_id,
        )
        event = MessageEvent(
            text=text,
            message_type=MessageType.TEXT,
            source=source,
            message_id=published_message_id,
            internal=bool(body.get("internal", False)),
        )

        try:
            await adapter.handle_message(event)
        except Exception as exc:
            logger.error("http_inject inject raised: %s", exc, exc_info=True)
            return _err("Failed to inject message (see server logs)",
                        code="inject_failed", status=502)
        logger.info(
            "http_inject accepted message → platform=%s session-source(user_id=%s chat_id=%s chat_type=%s)",
            target_platform.value, source.user_id, source.chat_id, source.chat_type,
        )
        return web.json_response(
            {
                "status": "accepted",
                "platform": target_platform.value,
                "chat_id": chat_id,
                "thread_id": thread_id,
                "message_id": published_message_id,
            },
            status=202,
        )


def check_requirements() -> bool:
    """Dependency gate: require ``aiohttp`` (ships with the Hermes ``messaging`` extra).

    Returning ``False`` keeps the platform out of the enabled set on a lean
    install instead of crashing discovery — ``connect()``/the handler import
    ``aiohttp`` lazily, so the module itself imports fine without it.
    """
    try:
        import aiohttp  # noqa: F401
        return True
    except ImportError:
        logger.warning(
            "http_inject unavailable: aiohttp is not installed "
            "(install the Hermes 'messaging' extra: pip install 'hermes-agent[messaging]')"
        )
        return False


def register(ctx):
    """Plugin entry point: called by the Hermes plugin system."""
    ctx.register_platform(
        name=PLATFORM_NAME,
        label="HTTP Inject",
        adapter_factory=lambda cfg: HttpInjectAdapter(cfg),
        check_fn=check_requirements,
        required_env=["API_SERVER_KEY"],
        install_hint="Requires the Hermes 'messaging' extra (aiohttp): pip install 'hermes-agent[messaging]'",
        emoji="📥",
        pii_safe=True,
    )
