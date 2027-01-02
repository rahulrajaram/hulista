"""Hierarchical supervision for actors.

Implements OTP-style supervision strategies:
- OneForOne: restart only the failed child
- OneForAll: restart all children when one fails
- RestForOne: restart the failed child and all children started after it
"""
from __future__ import annotations

import asyncio
import logging
import time
import weakref
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from asyncio_actors.actor import Actor, ActorRef
from asyncio_actors.supervision import RestartPolicy

logger = logging.getLogger(__name__)

# Backoff constants (shared with system.py)
_BACKOFF_BASE = 0.1
_BACKOFF_MAX = 5.0
_BACKOFF_FACTOR = 2.0


async def _sleep(delay: float) -> None:
    """Wrapper for backoff sleeps so tests can patch timing deterministically."""
    await asyncio.sleep(delay)


class SupervisorStrategy(Enum):
    ONE_FOR_ONE = "one_for_one"
    ONE_FOR_ALL = "one_for_all"
    REST_FOR_ONE = "rest_for_one"


class RestartType(Enum):
    PERMANENT = "permanent"    # Always restart
    TRANSIENT = "transient"    # Restart only if abnormal exit
    TEMPORARY = "temporary"    # Never restart


@dataclass(frozen=True)
class ChildSpec:
    """Specification for a child actor managed by a Supervisor."""
    actor_cls: type[Actor]
    restart: RestartType = RestartType.PERMANENT
    args: tuple[Any, ...] = ()
    kwargs: dict[str, Any] = field(default_factory=dict)


class Supervisor(Actor):
    """Actor that manages child actors with configurable restart strategies.

    Usage::

        class MyApp(Supervisor):
            strategy = SupervisorStrategy.ONE_FOR_ONE
            children_specs = [
                ChildSpec(WorkerA),
                ChildSpec(WorkerB, restart=RestartType.TRANSIENT),
            ]
    """

    strategy: SupervisorStrategy = SupervisorStrategy.ONE_FOR_ONE
    children_specs: list[ChildSpec] = []
    max_restarts: int = 5
    restart_window_seconds: float = 60.0

    def __init__(self) -> None:
        super().__init__()
        # Copy class-level children_specs to avoid shared mutable state
        self.children_specs = list(type(self).children_specs)
        self._children: list[tuple[ChildSpec, Actor, asyncio.Task]] = []
        self._consecutive_failures: dict[int, int] = {
            id(spec): 0 for spec in self.children_specs
        }
        self._restart_policies: dict[int, RestartPolicy] = {
            id(spec): RestartPolicy(
                max_restarts=self.max_restarts,
                restart_window_seconds=self.restart_window_seconds,
            )
            for spec in self.children_specs
        }
        self._restart_counts: dict[int, int] = {id(spec): 0 for spec in self.children_specs}
        self._exhausted_specs: set[int] = set()
        self._restarting_actors: weakref.WeakSet[Actor] = weakref.WeakSet()
        self._stopping: bool = False

    def _notify_child_restart(self, spec: ChildSpec) -> None:
        key = id(spec)
        attempt = self._restart_counts.get(key, 0) + 1
        self._restart_counts[key] = attempt
        self.on_child_restart(spec, attempt)

    def _remove_child(self, actor: Actor) -> None:
        self._children = [(s, a, t) for s, a, t in self._children if a is not actor]

    async def on_start(self) -> None:
        """Start all children defined in children_specs."""
        for spec in self.children_specs:
            await self._start_child(spec)

    def on_child_restart(self, spec: ChildSpec, attempt: int) -> None:
        """Optional hook called whenever a child is scheduled to restart."""

    def on_child_exhausted(self, spec: ChildSpec) -> None:
        """Optional hook called when a child exceeds max_restarts."""

    async def _start_child(
        self,
        spec: ChildSpec,
        *,
        previous_actor: Actor | None = None,
        preserve_inbox: bool = False,
    ) -> Actor:
        """Create and start a single child actor."""
        if self._stopping:
            raise RuntimeError("Supervisor is stopping")
        actor = spec.actor_cls(*spec.args, **spec.kwargs)
        if previous_actor is not None:
            if preserve_inbox and not previous_actor._inbox._closed:
                actor._inbox = previous_actor._inbox
            else:
                previous_actor._inbox.drain_into(actor._inbox)
            previous_actor._ref_target = actor
        task = asyncio.create_task(
            self._watch_child(spec, actor),
            name=f"child-{spec.actor_cls.__name__}",
        )
        if previous_actor is None:
            self._children.append((spec, actor, task))
        else:
            for i, (_, existing_actor, _) in enumerate(self._children):
                if existing_actor is previous_actor:
                    self._children[i] = (spec, actor, task)
                    break
            else:
                self._children.append((spec, actor, task))
        # Give child on_start a chance to run
        await asyncio.sleep(0)
        return actor

    async def _watch_child(self, spec: ChildSpec, actor: Actor) -> None:
        """Run a child actor and handle its exit with backoff and drain."""
        key = id(spec)
        while True:
            try:
                await actor._run()
                self._consecutive_failures[key] = 0
                if self._stopping or actor in self._restarting_actors:
                    self._restarting_actors.discard(actor)
                    return
                # Clean exit
                if spec.restart == RestartType.PERMANENT:
                    policy = self._restart_policies.setdefault(
                        key,
                        RestartPolicy(
                            max_restarts=self.max_restarts,
                            restart_window_seconds=self.restart_window_seconds,
                        ),
                    )
                    if not policy.should_restart(time.monotonic()):
                        logger.error(
                            "Child %s exceeded restart limit (%d in %.1fs); stopping restarts",
                            spec.actor_cls.__name__,
                            policy.max_restarts,
                            policy.restart_window_seconds,
                        )
                        self._exhausted_specs.add(key)
                        self._remove_child(actor)
                        self.on_child_exhausted(spec)
                        return
                    logger.info("Restarting permanent child %s after clean exit",
                                spec.actor_cls.__name__)
                    await self._handle_child_exit(spec, actor, normal=True)
                else:
                    self._remove_child(actor)
                return
            except Exception as e:
                if self._stopping or actor in self._restarting_actors:
                    self._restarting_actors.discard(actor)
                    return
                self._consecutive_failures[key] = self._consecutive_failures.get(key, 0) + 1
                logger.error("Child %s crashed: %s", spec.actor_cls.__name__, e)
                if spec.restart == RestartType.TEMPORARY:
                    logger.info("Not restarting temporary child %s",
                                spec.actor_cls.__name__)
                    self._remove_child(actor)
                    return

                policy = self._restart_policies.setdefault(
                    key,
                    RestartPolicy(
                        max_restarts=self.max_restarts,
                        restart_window_seconds=self.restart_window_seconds,
                    ),
                )
                if not policy.should_restart(time.monotonic()):
                    logger.error(
                        "Child %s exceeded restart limit (%d in %.1fs); stopping restarts",
                        spec.actor_cls.__name__,
                        policy.max_restarts,
                        policy.restart_window_seconds,
                    )
                    self._exhausted_specs.add(key)
                    self._remove_child(actor)
                    self.on_child_exhausted(spec)
                    return

                # Exponential backoff before restart
                delay = min(
                    _BACKOFF_BASE * (_BACKOFF_FACTOR ** (self._consecutive_failures[key] - 1)),
                    _BACKOFF_MAX,
                )
                await _sleep(delay)
                if self._stopping or actor in self._restarting_actors:
                    self._restarting_actors.discard(actor)
                    return

                await self._handle_child_exit(spec, actor, normal=False)
                return  # _handle_child_exit creates a new watcher task

    async def _handle_child_exit(self, spec: ChildSpec, actor: Actor, normal: bool) -> None:
        """Apply the supervisor strategy when a child exits."""
        if spec.restart == RestartType.TEMPORARY:
            return
        if spec.restart == RestartType.TRANSIENT and normal:
            return

        if self.strategy == SupervisorStrategy.ONE_FOR_ONE:
            await self._restart_child(spec, actor)
        elif self.strategy == SupervisorStrategy.ONE_FOR_ALL:
            await self._restart_all()
        elif self.strategy == SupervisorStrategy.REST_FOR_ONE:
            await self._restart_rest(spec)

    async def _restart_child(self, spec: ChildSpec, old_actor: Actor) -> None:
        """Restart a single child."""
        self._notify_child_restart(spec)
        await self._start_child(
            spec,
            previous_actor=old_actor,
            preserve_inbox=not old_actor._inbox._closed,
        )

    async def _restart_all(self) -> None:
        """Stop all children and restart non-exhausted, non-TEMPORARY ones."""
        if self._stopping:
            return
        children = list(self._children)
        # Stop all
        current_task = asyncio.current_task()
        for _, actor, task in children:
            self._restarting_actors.add(actor)
            await actor.stop()
            if task is not current_task:
                task.cancel()
        # Restart non-exhausted, non-TEMPORARY children
        for spec, old_actor, _ in children:
            if self._stopping:
                self._restarting_actors.discard(old_actor)
                return
            if id(spec) in self._exhausted_specs or spec.restart == RestartType.TEMPORARY:
                self._remove_child(old_actor)
                self._restarting_actors.discard(old_actor)
                continue
            self._notify_child_restart(spec)
            try:
                await self._start_child(spec, previous_actor=old_actor)
            finally:
                self._restarting_actors.discard(old_actor)

    async def _restart_rest(self, failed_spec: ChildSpec) -> None:
        """Restart the failed child and non-exhausted, non-TEMPORARY children started after it."""
        if self._stopping:
            return
        idx = None
        for i, (spec, _, _) in enumerate(self._children):
            if spec is failed_spec:
                idx = i
                break
        if idx is None:
            return

        # Stop and collect specs from idx onwards
        rest = list(self._children[idx:])
        current_task = asyncio.current_task()
        for spec, actor, task in rest:
            self._restarting_actors.add(actor)
            await actor.stop()
            if task is not current_task:
                task.cancel()
        # Restart non-exhausted, non-TEMPORARY children
        for spec, old_actor, _ in rest:
            if self._stopping:
                self._restarting_actors.discard(old_actor)
                return
            if id(spec) in self._exhausted_specs or spec.restart == RestartType.TEMPORARY:
                self._remove_child(old_actor)
                self._restarting_actors.discard(old_actor)
                continue
            self._notify_child_restart(spec)
            try:
                await self._start_child(
                    spec,
                    previous_actor=old_actor,
                    preserve_inbox=(spec is failed_spec and not old_actor._inbox._closed),
                )
            finally:
                self._restarting_actors.discard(old_actor)

    async def on_message(self, message: Any) -> Any:
        """Forward messages to children or handle supervisor commands."""
        return None

    async def on_stop(self) -> None:
        """Stop all children."""
        self._stopping = True
        children = list(self._children)
        self._children.clear()
        for _, actor, task in children:
            await actor.stop()
            task.cancel()

    def child_refs(self) -> list[ActorRef]:
        """Return ActorRefs for all managed children."""
        return [actor.ref() for _, actor, _ in self._children]
