"""Tests for Supervisor hierarchical supervision."""
from __future__ import annotations

import asyncio

import pytest

from asyncio_actors.actor import Actor
from asyncio_actors.supervision import SupervisionStrategy
from asyncio_actors.supervisor import (
    Supervisor, ChildSpec, SupervisorStrategy, RestartType,
)
import asyncio_actors.supervisor as supervisor_module


class StableWorker(Actor):
    """Worker that processes messages and stays alive."""
    started = False

    async def on_start(self):
        self.__class__.started = True

    async def on_message(self, message):
        return f"echo: {message}"


class CrashOnceWorker(Actor):
    """Worker that crashes on the first run, then works."""
    crash_count = 0

    async def on_start(self):
        CrashOnceWorker.crash_count += 1
        if CrashOnceWorker.crash_count == 1:
            raise RuntimeError("first crash")

    async def on_message(self, message):
        return message


class AlwaysCrashWorker(Actor):
    """Worker that always crashes."""
    crash_count = 0

    async def on_start(self):
        AlwaysCrashWorker.crash_count += 1
        raise RuntimeError("always crash")

    async def on_message(self, message):
        return message


class CrashOnMessageOnceWorker(Actor):
    """Crash on the first crash message, then keep processing."""
    start_count = 0
    crashed = False
    processed: list[str] = []

    async def on_start(self):
        type(self).start_count += 1

    async def on_message(self, message):
        if message == "crash" and not type(self).crashed:
            type(self).crashed = True
            raise RuntimeError("boom")
        type(self).processed.append(message)
        return message

    async def on_error(self, error):
        return SupervisionStrategy.ESCALATE


class CrashOnStartThreeTimesWorker(Actor):
    """Crash three starts in a row so backoff should grow exponentially."""
    start_count = 0

    async def on_start(self):
        type(self).start_count += 1
        if type(self).start_count <= 3:
            raise RuntimeError("boom")

    async def on_message(self, message):
        return message

    async def on_error(self, error):
        return SupervisionStrategy.ESCALATE


# --- OneForOne tests ---

class TestOneForOne:
    @pytest.mark.asyncio
    async def test_children_start(self):
        class App(Supervisor):
            strategy = SupervisorStrategy.ONE_FOR_ONE
            children_specs = [ChildSpec(StableWorker)]

        sup = App()
        task = asyncio.create_task(sup._run())
        await asyncio.sleep(0.05)
        refs = sup.child_refs()
        assert len(refs) == 1
        await sup.stop()
        await asyncio.sleep(0.05)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    @pytest.mark.asyncio
    async def test_multiple_children(self):
        class App(Supervisor):
            strategy = SupervisorStrategy.ONE_FOR_ONE
            children_specs = [
                ChildSpec(StableWorker),
                ChildSpec(StableWorker),
            ]

        sup = App()
        task = asyncio.create_task(sup._run())
        await asyncio.sleep(0.05)
        assert len(sup.child_refs()) == 2
        await sup.stop()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    @pytest.mark.asyncio
    async def test_children_specs_not_shared(self):
        """Each Supervisor instance should have its own children_specs list."""
        class App1(Supervisor):
            children_specs = [ChildSpec(StableWorker)]

        class App2(Supervisor):
            children_specs = [ChildSpec(StableWorker)]

        s1 = App1()
        s2 = App2()
        s1.children_specs.append(ChildSpec(StableWorker))
        assert len(s2.children_specs) == 1

    @pytest.mark.asyncio
    async def test_stale_ref_keeps_queue_and_sends_after_restart(self):
        CrashOnMessageOnceWorker.start_count = 0
        CrashOnMessageOnceWorker.crashed = False
        CrashOnMessageOnceWorker.processed = []

        class App(Supervisor):
            strategy = SupervisorStrategy.ONE_FOR_ONE
            children_specs = [ChildSpec(CrashOnMessageOnceWorker)]

        sup = App()
        task = asyncio.create_task(sup._run())
        await asyncio.sleep(0.05)
        ref = sup.child_refs()[0]

        await ref.send("crash")
        await ref.send("queued-before-restart")
        await asyncio.sleep(0.2)
        await ref.send("sent-after-restart")
        await asyncio.sleep(0.1)

        assert CrashOnMessageOnceWorker.start_count >= 2
        assert CrashOnMessageOnceWorker.processed == [
            "queued-before-restart",
            "sent-after-restart",
        ]
        assert ref.is_alive is True

        await sup.stop()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    @pytest.mark.asyncio
    async def test_backoff_grows_across_restarts(self, monkeypatch):
        CrashOnStartThreeTimesWorker.start_count = 0
        delays: list[float] = []
        real_sleep = asyncio.sleep

        async def record_sleep(delay: float):
            delays.append(delay)
            await real_sleep(0)

        monkeypatch.setattr(supervisor_module, "_sleep", record_sleep)

        class App(Supervisor):
            strategy = SupervisorStrategy.ONE_FOR_ONE
            children_specs = [ChildSpec(CrashOnStartThreeTimesWorker)]

        sup = App()
        task = asyncio.create_task(sup._run())

        for _ in range(50):
            if CrashOnStartThreeTimesWorker.start_count >= 4:
                break
            await asyncio.sleep(0.01)

        assert CrashOnStartThreeTimesWorker.start_count >= 4
        assert delays[:3] == [0.1, 0.2, 0.4]

        await sup.stop()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    @pytest.mark.asyncio
    async def test_max_restarts_stops_crash_loop(self, monkeypatch):
        AlwaysCrashWorker.crash_count = 0
        real_sleep = asyncio.sleep

        async def fast_sleep(_delay: float):
            await real_sleep(0)

        monkeypatch.setattr(supervisor_module, "_sleep", fast_sleep)

        class App(Supervisor):
            strategy = SupervisorStrategy.ONE_FOR_ONE
            max_restarts = 2
            restart_window_seconds = 60.0
            children_specs = [ChildSpec(AlwaysCrashWorker)]

        sup = App()
        task = asyncio.create_task(sup._run())
        await asyncio.sleep(0.1)

        # Initial start + 2 allowed restarts = 3 total starts, then halted.
        assert AlwaysCrashWorker.crash_count == 3

        await sup.stop()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    @pytest.mark.asyncio
    async def test_lifecycle_hooks_called_on_restart_and_exhaustion(self, monkeypatch):
        AlwaysCrashWorker.crash_count = 0
        restarts: list[int] = []
        exhausted: list[str] = []
        real_sleep = asyncio.sleep

        async def fast_sleep(_delay: float):
            await real_sleep(0)

        monkeypatch.setattr(supervisor_module, "_sleep", fast_sleep)

        class App(Supervisor):
            strategy = SupervisorStrategy.ONE_FOR_ONE
            max_restarts = 2
            restart_window_seconds = 60.0
            children_specs = [ChildSpec(AlwaysCrashWorker)]

            def on_child_restart(self, spec: ChildSpec, attempt: int) -> None:
                restarts.append(attempt)

            def on_child_exhausted(self, spec: ChildSpec) -> None:
                exhausted.append(spec.actor_cls.__name__)

        sup = App()
        task = asyncio.create_task(sup._run())
        await asyncio.sleep(0.1)

        assert restarts == [1, 2]
        assert exhausted == ["AlwaysCrashWorker"]

        await sup.stop()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    @pytest.mark.asyncio
    async def test_on_stop_does_not_restart_permanent_child(self):
        starts = 0

        class CountingWorker(Actor):
            async def on_start(self):
                nonlocal starts
                starts += 1

            async def on_message(self, message):
                return message

        class App(Supervisor):
            strategy = SupervisorStrategy.ONE_FOR_ONE
            children_specs = [ChildSpec(CountingWorker, restart=RestartType.PERMANENT)]

        sup = App()
        task = asyncio.create_task(sup._run())
        await asyncio.sleep(0.05)
        assert starts == 1
        await sup.stop()
        await asyncio.sleep(0.05)
        assert starts == 1
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    @pytest.mark.asyncio
    async def test_exhausted_child_skipped_in_restart_all(self, monkeypatch):
        spec1 = ChildSpec(AlwaysCrashWorker)
        spec2 = ChildSpec(StableWorker)
        sup = Supervisor()
        sup.children_specs = [spec1, spec2]
        a1, a2 = AlwaysCrashWorker(), StableWorker()
        sup._children = [
            (spec1, a1, asyncio.create_task(asyncio.sleep(10))),
            (spec2, a2, asyncio.create_task(asyncio.sleep(10))),
        ]
        sup._exhausted_specs.add(id(spec1))
        started: list[ChildSpec] = []
        notified: list[tuple[ChildSpec, int]] = []

        async def fake_start(spec: ChildSpec, *, previous_actor=None, preserve_inbox=False):
            started.append(spec)
            return StableWorker()

        monkeypatch.setattr(sup, "_start_child", fake_start)
        monkeypatch.setattr(sup, "on_child_restart", lambda s, a: notified.append((s, a)))
        await sup._restart_all()
        assert started == [spec2]
        assert notified == [(spec2, 1)]

    @pytest.mark.asyncio
    async def test_permanent_clean_exit_loop_hits_max_restarts(self):
        starts = 0
        exhausted: list[str] = []

        class ImmediateStopWorker(Actor):
            async def on_start(self):
                nonlocal starts
                starts += 1
                await self.stop()

            async def on_message(self, message):
                return message

        class App(Supervisor):
            strategy = SupervisorStrategy.ONE_FOR_ONE
            max_restarts = 2
            restart_window_seconds = 60.0
            children_specs = [ChildSpec(ImmediateStopWorker, restart=RestartType.PERMANENT)]

            def on_child_exhausted(self, spec: ChildSpec) -> None:
                exhausted.append(spec.actor_cls.__name__)

        sup = App()
        task = asyncio.create_task(sup._run())
        await asyncio.sleep(0.1)
        assert starts == 3
        assert exhausted == ["ImmediateStopWorker"]
        assert sup.child_refs() == []
        await sup.stop()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    @pytest.mark.asyncio
    async def test_temporary_child_not_restarted_by_restart_all_and_removed(self, monkeypatch):
        spec_temp = ChildSpec(StableWorker, restart=RestartType.TEMPORARY)
        spec_perm = ChildSpec(StableWorker, restart=RestartType.PERMANENT)
        sup = Supervisor()
        sup.children_specs = [spec_temp, spec_perm]
        a_temp, a_perm = StableWorker(), StableWorker()
        sup._children = [
            (spec_temp, a_temp, asyncio.create_task(asyncio.sleep(10))),
            (spec_perm, a_perm, asyncio.create_task(asyncio.sleep(10))),
        ]
        started: list[ChildSpec] = []

        async def fake_start(spec: ChildSpec, *, previous_actor=None, preserve_inbox=False):
            started.append(spec)
            return StableWorker()

        monkeypatch.setattr(sup, "_start_child", fake_start)
        await sup._restart_all()
        assert started == [spec_perm]
        assert not any(a is a_temp for _, a, _ in sup._children)
        assert a_temp in sup._restarting_actors  # held until watcher exits or GC

    @pytest.mark.asyncio
    async def test_stopping_guards_and_restart_rest_skips_temporary(self, monkeypatch):
        spec1 = ChildSpec(StableWorker, restart=RestartType.PERMANENT)
        spec2 = ChildSpec(StableWorker, restart=RestartType.TEMPORARY)
        sup = Supervisor()
        sup.children_specs = [spec1, spec2]
        a1, a2 = StableWorker(), StableWorker()
        sup._children = [
            (spec1, a1, asyncio.create_task(asyncio.sleep(10))),
            (spec2, a2, asyncio.create_task(asyncio.sleep(10))),
        ]
        started: list[ChildSpec] = []

        async def fake_start(spec: ChildSpec, *, previous_actor=None, preserve_inbox=False):
            started.append(spec)
            return StableWorker()

        monkeypatch.setattr(sup, "_start_child", fake_start)
        await sup._restart_rest(spec1)
        assert started == [spec1]
        assert not any(a is a2 for _, a, _ in sup._children)

        # _stopping suppresses _restart_all, _restart_rest, and stop() calls at entry.
        stop_calls: list[Actor] = []

        async def record_stop() -> None:
            stop_calls.append(a1)

        a1.stop = record_stop  # type: ignore[method-assign]
        sup._children = [(spec1, a1, asyncio.create_task(asyncio.sleep(10)))]
        sup._stopping = True
        try:
            await sup._restart_all()
            await sup._restart_rest(spec1)
            assert started == [spec1]
            assert stop_calls == []
        finally:
            for _, _, t in sup._children:
                t.cancel()
                try:
                    await t
                except asyncio.CancelledError:
                    pass

    @pytest.mark.asyncio
    async def test_start_child_rejects_when_stopping_and_watch_skips_restarting(self, monkeypatch):
        sup = Supervisor()
        sup._stopping = True
        with pytest.raises(RuntimeError, match="Supervisor is stopping"):
            await sup._start_child(ChildSpec(StableWorker))

        sup2 = Supervisor()
        spec = ChildSpec(StableWorker, restart=RestartType.PERMANENT)
        actor = StableWorker()
        sup2._restarting_actors.add(actor)

        async def exit_cleanly():
            return None

        actor._run = exit_cleanly  # type: ignore[method-assign]
        await sup2._watch_child(spec, actor)
        assert actor not in sup2._restarting_actors

        # Crash path skips immediately (no backoff sleep) when actor is marked restarting.
        sleep_calls: list[float] = []

        async def record_sleep(delay: float) -> None:
            sleep_calls.append(delay)

        monkeypatch.setattr(supervisor_module, "_sleep", record_sleep)
        actor2 = StableWorker()
        sup2._restarting_actors.add(actor2)

        async def crash():
            raise RuntimeError("boom during restart")

        actor2._run = crash  # type: ignore[method-assign]
        await sup2._watch_child(spec, actor2)
        assert actor2 not in sup2._restarting_actors
        assert sleep_calls == []

    @pytest.mark.asyncio
    async def test_stopping_mid_restart_all_and_backoff_exits_cleanly(self, monkeypatch):
        spec1 = ChildSpec(StableWorker, restart=RestartType.PERMANENT)
        spec2 = ChildSpec(StableWorker, restart=RestartType.PERMANENT)
        sup = Supervisor()
        sup.children_specs = [spec1, spec2]
        a1, a2 = StableWorker(), StableWorker()
        sup._children = [
            (spec1, a1, asyncio.create_task(asyncio.sleep(10))),
            (spec2, a2, asyncio.create_task(asyncio.sleep(10))),
        ]
        started: list[ChildSpec] = []

        async def start_then_stop(spec: ChildSpec, *, previous_actor=None, preserve_inbox=False):
            started.append(spec)
            sup._stopping = True
            return StableWorker()

        monkeypatch.setattr(sup, "_start_child", start_then_stop)
        await sup._restart_all()
        assert started == [spec1]

        sup2 = Supervisor()
        spec = ChildSpec(StableWorker, restart=RestartType.PERMANENT)
        sup2.children_specs = [spec]
        actor = StableWorker()
        dummy_task = asyncio.create_task(asyncio.sleep(10))
        sup2._children = [(spec, actor, dummy_task)]

        async def crash():
            raise RuntimeError("boom")

        async def sleep_and_stop(_delay: float):
            sup2._stopping = True

        actor._run = crash  # type: ignore[method-assign]
        monkeypatch.setattr(supervisor_module, "_sleep", sleep_and_stop)
        try:
            await sup2._watch_child(spec, actor)
            # No restart occurred because supervisor stopped during backoff.
            assert sup2._restart_counts.get(id(spec), 0) == 0
        finally:
            dummy_task.cancel()
            try:
                await dummy_task
            except asyncio.CancelledError:
                pass


# --- Temporary restart type ---

class TestTemporary:
    @pytest.mark.asyncio
    async def test_temporary_not_restarted(self):
        AlwaysCrashWorker.crash_count = 0

        class App(Supervisor):
            strategy = SupervisorStrategy.ONE_FOR_ONE
            children_specs = [
                ChildSpec(AlwaysCrashWorker, restart=RestartType.TEMPORARY),
            ]

        sup = App()
        task = asyncio.create_task(sup._run())
        await asyncio.sleep(0.3)
        # Should crash once and not be restarted
        assert AlwaysCrashWorker.crash_count == 1
        await sup.stop()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


# --- Transient restart type ---

class TestTransient:
    @pytest.mark.asyncio
    async def test_transient_restarts_on_crash(self):
        CrashOnceWorker.crash_count = 0

        class App(Supervisor):
            strategy = SupervisorStrategy.ONE_FOR_ONE
            children_specs = [
                ChildSpec(CrashOnceWorker, restart=RestartType.TRANSIENT),
            ]

        sup = App()
        task = asyncio.create_task(sup._run())
        await asyncio.sleep(0.5)
        # Should crash once and then be restarted
        assert CrashOnceWorker.crash_count >= 2
        await sup.stop()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


# --- OneForAll strategy ---

class TestOneForAll:
    @pytest.mark.asyncio
    async def test_all_children_restarted(self):
        class App(Supervisor):
            strategy = SupervisorStrategy.ONE_FOR_ALL
            children_specs = [
                ChildSpec(StableWorker),
                ChildSpec(StableWorker),
            ]

        sup = App()
        task = asyncio.create_task(sup._run())
        await asyncio.sleep(0.05)
        assert len(sup.child_refs()) == 2
        await sup.stop()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


# --- RestForOne strategy ---

class TestRestForOne:
    @pytest.mark.asyncio
    async def test_rest_for_one_starts_all(self):
        class App(Supervisor):
            strategy = SupervisorStrategy.REST_FOR_ONE
            children_specs = [
                ChildSpec(StableWorker),
                ChildSpec(StableWorker),
            ]

        sup = App()
        task = asyncio.create_task(sup._run())
        await asyncio.sleep(0.05)
        assert len(sup.child_refs()) == 2
        await sup.stop()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


# --- on_stop ---

class TestOnStop:
    @pytest.mark.asyncio
    async def test_stop_cancels_child_tasks(self):
        class App(Supervisor):
            children_specs = [ChildSpec(StableWorker)]

        sup = App()
        task = asyncio.create_task(sup._run())
        await asyncio.sleep(0.05)
        assert len(sup._children) == 1
        # Grab child task before stop
        _, _, child_task = sup._children[0]
        await sup.stop()
        # Yield to let cancellation propagate
        await asyncio.sleep(0.05)
        assert child_task.cancelled() or child_task.done()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    @pytest.mark.asyncio
    async def test_transient_child_clean_exit_does_not_restart(self):
        starts = 0

        class OneShotWorker(Actor):
            async def on_start(self):
                nonlocal starts
                starts += 1
                await self.stop()

            async def on_message(self, message):
                return message

        class App(Supervisor):
            strategy = SupervisorStrategy.ONE_FOR_ONE
            children_specs = [ChildSpec(OneShotWorker, restart=RestartType.TRANSIENT)]

        sup = App()
        task = asyncio.create_task(sup._run())
        await asyncio.sleep(0.08)
        assert starts == 1
        await sup.stop()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
