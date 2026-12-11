"""Bilibili 私信会话重连契约：指数退避+抖动+上限、上限后冷却再试探、旧会话关闭、稳定后重置、停止不重连。"""

import asyncio
import logging
import types

import pytest

import BilibiliAdapter.Core as core
from BilibiliAdapter.Core import BilibiliAdapter, _AccountRuntime


class FakeSession:
    """离线 Session 桩：run 行为由工厂注入，close 记录调用。"""

    def __init__(self, credential, behavior):
        self.credential = credential
        self.behavior = behavior
        self.handlers = {}
        self.close_calls = 0
        self.run_calls = 0

    def on(self, event_type):
        def deco(fn):
            self.handlers[event_type] = fn
            return fn
        return deco

    async def run(self, exclude_self=True):
        self.run_calls += 1
        return await self.behavior(self)

    async def close(self):
        self.close_calls += 1


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def monotonic(self):
        return self.now


def make_adapter(monkeypatch):
    adapter = BilibiliAdapter.__new__(BilibiliAdapter)
    adapter.logger = logging.getLogger("bilibili-reconnect-test")
    adapter._running = True
    adapter._sessions = {}
    adapter.meta_calls = []

    async def emit_meta(kind, bot_id, **kwargs):
        adapter.meta_calls.append(kind)

    adapter.emit_meta = emit_meta
    return adapter


def make_rt():
    return _AccountRuntime("bot", types.SimpleNamespace(), "123", object())


def install_sessions(monkeypatch, behaviors):
    created = []

    def factory(credential):
        behavior = behaviors[len(created)] if len(created) < len(behaviors) else behaviors[-1]
        session = FakeSession(credential, behavior)
        created.append(session)
        return session

    monkeypatch.setattr(core, "bili_session", types.SimpleNamespace(
        Session=factory,
        EventType=types.SimpleNamespace(TEXT="text", PICTURE="picture", WITHDRAW="withdraw"),
    ))
    return created


def patch_sleep(monkeypatch, adapter, delays, stop_after):
    async def fake_sleep(delay):
        delays.append(delay)
        if len(delays) >= stop_after:
            adapter._running = False

    monkeypatch.setattr(core.asyncio, "sleep", fake_sleep)


def test_backoff_sequence_exponential_capped_and_jittered():
    adapter = BilibiliAdapter.__new__(BilibiliAdapter)
    base = adapter.RECONNECT_BASE_DELAY
    cap = adapter.RECONNECT_MAX_DELAY
    jitter = adapter.RECONNECT_JITTER
    for n in range(1, adapter.RECONNECT_MAX_FAILURES):
        expected = min(base * (2 ** (n - 1)), cap)
        for _ in range(20):
            delay = adapter._reconnect_delay(n)
            assert expected * (1 - jitter) <= delay <= expected * (1 + jitter)


def test_cooldown_after_cap_and_never_stops():
    adapter = BilibiliAdapter.__new__(BilibiliAdapter)
    assert adapter._reconnect_delay(adapter.RECONNECT_MAX_FAILURES) == adapter.RECONNECT_COOLDOWN
    assert adapter._reconnect_delay(adapter.RECONNECT_MAX_FAILURES + 5) == adapter.RECONNECT_COOLDOWN


@pytest.mark.asyncio
async def test_run_account_reconnects_after_exception(monkeypatch):
    adapter = make_adapter(monkeypatch)

    async def boom(session):
        raise RuntimeError("stub drop")

    async def stop(session):
        adapter._running = False

    created = install_sessions(monkeypatch, [boom, stop])
    delays = []
    patch_sleep(monkeypatch, adapter, delays, stop_after=5)

    await asyncio.wait_for(adapter._run_account(make_rt()), timeout=5)

    assert len(created) == 2
    assert created[0].close_calls == 1
    assert len(delays) == 1
    base = adapter.RECONNECT_BASE_DELAY
    assert base * (1 - adapter.RECONNECT_JITTER) <= delays[0] <= base * (1 + adapter.RECONNECT_JITTER)
    assert adapter.meta_calls == ["disconnect", "connect"]


@pytest.mark.asyncio
async def test_run_account_cooldown_then_probes_again(monkeypatch):
    adapter = make_adapter(monkeypatch)

    async def boom(session):
        raise RuntimeError("stub drop")

    created = install_sessions(monkeypatch, [boom])
    delays = []
    stop_after = adapter.RECONNECT_MAX_FAILURES + 2
    patch_sleep(monkeypatch, adapter, delays, stop_after=stop_after)

    await asyncio.wait_for(adapter._run_account(make_rt()), timeout=5)

    assert len(created) == stop_after
    assert delays[0] < delays[1] < delays[2]
    assert delays[-1] == adapter.RECONNECT_COOLDOWN
    assert delays[-2] == adapter.RECONNECT_COOLDOWN
    assert all(s.close_calls == 1 for s in created[:-1])


@pytest.mark.asyncio
async def test_backoff_resets_after_stable_session(monkeypatch):
    adapter = make_adapter(monkeypatch)
    clock = FakeClock()
    monkeypatch.setattr(core, "_time", clock)

    async def boom(session):
        raise RuntimeError("stub drop")

    async def stable_then_drop(session):
        clock.now += adapter.RECONNECT_STABLE_SECS + 1
        raise RuntimeError("stub drop after stable")

    install_sessions(monkeypatch, [boom, stable_then_drop, boom])
    delays = []
    patch_sleep(monkeypatch, adapter, delays, stop_after=3)

    await asyncio.wait_for(adapter._run_account(make_rt()), timeout=5)

    base = adapter.RECONNECT_BASE_DELAY
    jitter = adapter.RECONNECT_JITTER
    assert delays[0] <= base * (1 + jitter)
    assert delays[1] <= base * (1 + jitter)
    assert delays[2] > base * (1 + jitter)


@pytest.mark.asyncio
async def test_run_account_stops_without_reconnect(monkeypatch):
    adapter = make_adapter(monkeypatch)

    async def stop(session):
        adapter._running = False

    created = install_sessions(monkeypatch, [stop])
    delays = []
    patch_sleep(monkeypatch, adapter, delays, stop_after=5)

    await asyncio.wait_for(adapter._run_account(make_rt()), timeout=5)

    assert len(created) == 1
    assert delays == []
    assert adapter.meta_calls == []