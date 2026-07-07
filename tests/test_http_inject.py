"""Unit tests for the http-inject platform plugin.

Run against an isolated venv with hermes-agent (editable) + aiohttp installed:
    python -m pytest -q

The handler is exercised directly with a fake gateway runner + mocked target
adapter, mirroring the former in-core
tests/gateway/test_api_server.py::TestInboundMessageInjection.
"""

import collections
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from gateway.config import Platform
from gateway.platforms.base import SendResult, MessageType
from gateway.session import SessionSource, build_session_key

# Loaded by tests/conftest.py (repo root on sys.path + adapter.py imported).
import http_inject_adapter as adapter_mod

HttpInjectAdapter = adapter_mod.HttpInjectAdapter


class FakeRequest:
    def __init__(self, body, headers=None):
        self._body = body
        self.headers = headers or {}

    async def json(self):
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


def _make_adapter(api_key="", rate=0):
    a = HttpInjectAdapter.__new__(HttpInjectAdapter)
    a._api_key = api_key
    a._rate_limit_per_min = rate
    a._rl_hits = collections.deque()
    return a


def _fake_tg():
    tg = SimpleNamespace()
    tg.is_connected = True
    tg.send = AsyncMock(return_value=SendResult(success=True, message_id="42"))
    tg.handle_message = AsyncMock()
    return tg


def _fake_runner(tg):
    return SimpleNamespace(
        adapters={Platform.TELEGRAM: tg},
        config=SimpleNamespace(
            get_home_channel=lambda p: SimpleNamespace(chat_id="343306087", name="Home")
        ),
    )


@pytest.mark.asyncio
async def test_inject_dispatches_and_builds_source(monkeypatch):
    tg = _fake_tg()
    monkeypatch.setattr("gateway.run._gateway_runner_ref", lambda: _fake_runner(tg))
    a = _make_adapter()
    resp = await a._handle_inbound_message(
        FakeRequest({"platform": "telegram", "text": "hello from http", "chat_id": "343306087"})
    )
    assert resp.status == 202
    # Published as plain text — the legacy 👤 prefix is intentionally dropped.
    tg.send.assert_awaited_once_with("343306087", "hello from http", metadata=None)
    tg.handle_message.assert_awaited_once()
    event = tg.handle_message.await_args.args[0]
    assert event.text == "hello from http"
    assert event.message_type == MessageType.TEXT
    assert event.source.platform == Platform.TELEGRAM
    assert event.source.chat_id == "343306087"


@pytest.mark.asyncio
async def test_auth_rejects_without_bearer():
    a = _make_adapter(api_key="s3cret")
    resp = await a._handle_inbound_message(FakeRequest({"text": "x"}))
    assert resp.status == 401


@pytest.mark.asyncio
async def test_auth_accepts_valid_bearer(monkeypatch):
    tg = _fake_tg()
    monkeypatch.setattr("gateway.run._gateway_runner_ref", lambda: _fake_runner(tg))
    a = _make_adapter(api_key="s3cret")
    resp = await a._handle_inbound_message(
        FakeRequest({"text": "hi", "chat_id": "1"}, headers={"Authorization": "Bearer s3cret"})
    )
    assert resp.status == 202


@pytest.mark.asyncio
async def test_missing_message_returns_400():
    a = _make_adapter()
    resp = await a._handle_inbound_message(FakeRequest({"chat_id": "1"}))
    assert resp.status == 400


@pytest.mark.asyncio
async def test_message_and_content_aliases_rejected():
    a = _make_adapter()
    for body in ({"message": "x", "chat_id": "1"}, {"content": "x", "chat_id": "1"}):
        resp = await a._handle_inbound_message(FakeRequest(body))
        assert resp.status == 400


@pytest.mark.asyncio
async def test_multi_user_sources_isolated(monkeypatch):
    """Different Telegram users get distinct session keys — no context mixing."""
    keys = []
    for uid, cid in (("111", "111"), ("222", "222")):
        tg = _fake_tg()
        monkeypatch.setattr("gateway.run._gateway_runner_ref", lambda tg=tg: _fake_runner(tg))
        a = _make_adapter()
        resp = await a._handle_inbound_message(
            FakeRequest({"platform": "telegram", "text": "hi",
                         "chat_id": cid, "user_id": uid, "user_name": "u"})
        )
        assert resp.status == 202
        src = tg.handle_message.await_args.args[0].source
        assert src.user_id == uid and src.chat_id == cid
        keys.append(build_session_key(src))
    assert keys[0] != keys[1]


@pytest.mark.asyncio
async def test_send_exception_returns_502(monkeypatch):
    tg = _fake_tg()
    tg.send = AsyncMock(side_effect=RuntimeError("boom"))
    monkeypatch.setattr("gateway.run._gateway_runner_ref", lambda: _fake_runner(tg))
    a = _make_adapter()
    resp = await a._handle_inbound_message(FakeRequest({"text": "hi", "chat_id": "1"}))
    assert resp.status == 502


@pytest.mark.asyncio
async def test_handle_message_exception_returns_502(monkeypatch):
    tg = _fake_tg()
    tg.handle_message = AsyncMock(side_effect=RuntimeError("boom"))
    monkeypatch.setattr("gateway.run._gateway_runner_ref", lambda: _fake_runner(tg))
    a = _make_adapter()
    resp = await a._handle_inbound_message(
        FakeRequest({"text": "hi", "chat_id": "1", "publish": False})
    )
    assert resp.status == 502


@pytest.mark.asyncio
async def test_publish_false_skips_outbound_send(monkeypatch):
    tg = _fake_tg()
    monkeypatch.setattr("gateway.run._gateway_runner_ref", lambda: _fake_runner(tg))
    a = _make_adapter()
    resp = await a._handle_inbound_message(
        FakeRequest({"platform": "telegram", "text": "quiet", "chat_id": "1", "publish": False})
    )
    assert resp.status == 202
    tg.send.assert_not_awaited()
    tg.handle_message.assert_awaited_once()


def test_env_int_default():
    assert adapter_mod._env_int(None, None, default=256 * 1024) == 256 * 1024


def test_env_int_first_truthy_wins():
    assert adapter_mod._env_int("1024", None, default=256 * 1024) == 1024
    assert adapter_mod._env_int(None, 2048, default=256 * 1024) == 2048


def test_env_int_garbage_falls_back():
    assert adapter_mod._env_int("not-a-number", None, default=256 * 1024) == 256 * 1024


def test_is_loopback():
    assert adapter_mod._is_loopback("127.0.0.1")
    assert adapter_mod._is_loopback("::1")
    assert adapter_mod._is_loopback("localhost")
    assert not adapter_mod._is_loopback("0.0.0.0")
    assert not adapter_mod._is_loopback("10.0.0.5")


@pytest.mark.asyncio
async def test_connect_refuses_open_bind_without_key():
    a = HttpInjectAdapter.__new__(HttpInjectAdapter)
    a._api_key = ""
    a._host = "0.0.0.0"
    a._port = 8643
    a._app_runner = None
    a._site = None
    assert await a.connect() is False
    assert a._running is False


def test_register_exposes_platform():
    calls = {}

    class Ctx:
        def register_platform(self, **kw):
            calls.update(kw)

    adapter_mod.register(Ctx())
    assert calls["name"] == "http_inject"
    assert "API_SERVER_KEY" in calls["required_env"]
    assert callable(calls["adapter_factory"])
