"""异常路径契约：断线重连清理失败留痕、关闭超时软降级、坏响应抛错留痕、shutdown 清理失败不崩溃。"""

import asyncio
import logging
import types

import pytest

import BilibiliAdapter.Core as core
import BilibiliAdapter.QrConnect as qr
from BilibiliAdapter.Core import BilibiliAdapter, _AccountRuntime
from BilibiliAdapter.QrConnect import QrLoginError, _json_or_raise


class FakeSession:
    """离线 Session 桩：run/close 行为可注入。"""

    def __init__(self, run_behavior=None, close_behavior=None):
        self.run_behavior = run_behavior
        self.close_behavior = close_behavior
        self.close_calls = 0

    def on(self, event_type):
        def deco(fn):
            return fn
        return deco

    async def run(self, exclude_self=True):
        if self.run_behavior:
            return await self.run_behavior(self)

    async def close(self):
        self.close_calls += 1
        if self.close_behavior:
            return await self.close_behavior(self)


def make_adapter():
    adapter = BilibiliAdapter.__new__(BilibiliAdapter)
    adapter.logger = logging.getLogger("bilibili-exc-test")
    adapter._running = True
    adapter._sessions = {}
    adapter._account_tasks = {}
    adapter._runtimes = {}

    async def emit_meta(kind, bot_id, **kwargs):
        return None

    adapter.emit_meta = emit_meta
    return adapter


def make_rt():
    return _AccountRuntime("bot", types.SimpleNamespace(), "123", object())


def install_session(monkeypatch, session):
    monkeypatch.setattr(core, "bili_session", types.SimpleNamespace(
        Session=lambda credential: session,
        EventType=types.SimpleNamespace(TEXT="text", PICTURE="picture", WITHDRAW="withdraw"),
    ))


def patch_sleep(monkeypatch, adapter, stop_after):
    delays = []

    async def fake_sleep(delay):
        delays.append(delay)
        if len(delays) >= stop_after:
            adapter._running = False

    monkeypatch.setattr(core.asyncio, "sleep", fake_sleep)
    return delays


@pytest.mark.asyncio
async def test_disconnect_close_failure_logged_and_reconnects(monkeypatch, caplog):
    """断线：run 异常退出且旧会话 close 失败 → error+debug 留痕，仍按退避重连。"""
    adapter = make_adapter()

    async def boom(session):
        raise RuntimeError("stub drop")

    async def bad_close(session):
        raise OSError("stub close fail")

    session = FakeSession(run_behavior=boom, close_behavior=bad_close)
    install_session(monkeypatch, session)
    delays = patch_sleep(monkeypatch, adapter, stop_after=1)

    with caplog.at_level(logging.DEBUG):
        await asyncio.wait_for(adapter._run_account(make_rt()), timeout=5)

    assert len(delays) == 1
    assert session.close_calls == 1
    assert any(r.levelno == logging.ERROR and "异常退出" in r.message for r in caplog.records)
    assert any(
        r.levelno == logging.DEBUG and "关闭旧私信会话失败" in r.message and "bot" in r.message
        for r in caplog.records
    )


@pytest.mark.asyncio
async def test_close_timeout_soft_degrades(monkeypatch, caplog):
    """超时：旧会话 close 挂起超过 SESSION_CLOSE_TIMEOUT → debug 留痕，重连不被阻塞。"""
    adapter = make_adapter()
    adapter.SESSION_CLOSE_TIMEOUT = 0.05

    async def boom(session):
        raise RuntimeError("stub drop")

    async def hang_close(session):
        await asyncio.Event().wait()

    session = FakeSession(run_behavior=boom, close_behavior=hang_close)
    install_session(monkeypatch, session)
    delays = patch_sleep(monkeypatch, adapter, stop_after=1)

    with caplog.at_level(logging.DEBUG):
        await asyncio.wait_for(adapter._run_account(make_rt()), timeout=5)

    assert len(delays) == 1
    assert any(
        r.levelno == logging.DEBUG and "关闭旧私信会话失败" in r.message for r in caplog.records
    )


@pytest.mark.asyncio
async def test_qr_bad_response_raises_with_trace(monkeypatch, caplog):
    """坏响应：扫码轮询响应非 JSON 且文本不可读 → 抛 QrLoginError，debug 留痕不含响应体。"""
    monkeypatch.setattr(qr, "_logger", logging.getLogger("bilibili-qr-exc-test"))

    class BadResp:
        async def json(self):
            raise ValueError("stub not json")

        async def text(self):
            raise OSError("stub body consumed")

    with caplog.at_level(logging.DEBUG):
        with pytest.raises(QrLoginError):
            await _json_or_raise(BadResp(), "扫码轮询")

    assert any(r.levelno == logging.DEBUG and "响应文本读取失败" in r.message for r in caplog.records)


@pytest.mark.asyncio
async def test_shutdown_cleanup_failures_logged_not_raised(monkeypatch, caplog):
    """关闭清理：会话 close/元事件/面板注销失败均 debug 留痕，不崩溃。"""
    adapter = make_adapter()

    async def bad_close(session):
        raise OSError("stub close fail")

    adapter._sessions["bot"] = FakeSession(close_behavior=bad_close)
    adapter._runtimes["bot"] = make_rt()

    async def bad_emit(kind, bot_id, **kwargs):
        raise RuntimeError("stub emit fail")

    adapter.emit_meta = bad_emit

    def bad_unregister(section_id):
        raise RuntimeError("stub dashboard absent")

    monkeypatch.setattr(core, "sdk", types.SimpleNamespace(
        Dashboard=types.SimpleNamespace(unregister_section=bad_unregister)
    ))

    with caplog.at_level(logging.DEBUG):
        await asyncio.wait_for(adapter.shutdown(), timeout=5)

    assert adapter._sessions == {}
    messages = [r.message for r in caplog.records if r.levelno == logging.DEBUG]
    assert any("关闭私信会话失败" in m for m in messages)
    assert any("disconnect 元事件失败" in m for m in messages)
    assert any("注销面板扫码扩展区失败" in m for m in messages)