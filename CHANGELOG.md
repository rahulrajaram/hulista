# Changelog

All notable changes to this project will be documented in this file.

## 0.3.0 - 2027-01-02

### Added

- `fp-combinators`: `Result.async_tap(on_ok, on_err=None)` and `Result.async_tap_err(on_err)` for async side effects in Result pipelines, with updated `.pyi` stubs.
- `asyncio-actors`: `CircuitBreaker(on_state_change=...)` callback on state transitions and `Supervisor` lifecycle hooks (`on_child_restart`, `on_child_exhausted`).
- `benchmarks`: add `TransientSet` benchmark and budget in `benchmarks/budgets.toml`.
- CI: add Pyright check job covering all 8 production packages and all 9 test directories (`.github/workflows/tests.yml`), and expand wheel smoke test in `.github/workflows/publish.yml`.
- Tests: add regression tests for dispatch cache invalidation on higher-priority registration, cancelled task `Failure(CancelledError)` outcomes in `CollectorTaskGroup.outcomes()`, and `RestartType.TRANSIENT` clean-exit behavior in `Supervisor`.

### Changed

- Docs: migrate from Material for MkDocs to native Zensical (`zensical>=0.1.8`) with `zensical.toml`, replacing `mkdocs.yml` across `Makefile`, `.github/workflows/docs.yml`, and `docs/zensical-migration.md`.
- CI: promote Python 3.14 and 3.15 off prerelease/experimental status in `.github/workflows/tests.yml`.
- Refactoring: reduce complexity and duplication in `persistent_collections/_diff.py`, `asyncio_actors/dispatch_actor.py`, `asyncio_actors/actor.py`, `live_dispatch/_dispatcher.py` (`_register_handler` and `_resolve_primary`), `taskgroup_collect/_collector.py` (`_wait_for_tasks` and `_build_outcomes`), and `fp_combinators/_result.py` (`_close_remaining_coroutines`).

### Fixed

- `asyncio-actors`: track restarting actors with `weakref.WeakSet[Actor]` instead of `set[int]` to prevent CPython `id()` reuse races, retain markers until watcher exit, enforce `RestartPolicy` on `PERMANENT` clean exits, and fix `Inbox` edge cases.
- `asyncio-actors`: add missing default values for `sender`, `correlation_id`, and `timestamp` on `Envelope` in `actor.pyi`.
- `persistent-collections`: add missing `__init__` overloads on `TransientMap` in `persistent_map.pyi` (matching `TransientSet` and `TransientVector`).
- `fp-combinators`: close remaining unawaited coroutines on `BaseException` as well as `Err` in `async_sequence()`.
- Tests: resolve all Pyright errors across test suites (including the `TrackingActor` annotation bug in `test_actor.py`, `Iterator` generator return annotation in `test_result_new.py`, and `on_message` overrides/narrowing across actor, taskgroup, and HAMT tests).

## 0.2.0 - 2027-01-01

### Added

- `fp-combinators`: `Result.tap(on_ok, on_err=None)` and `Result.tap_err(on_err)` for side-effects in pipelines without destructuring or re-wrapping (closes #51).
- `persistent-collections`: `TransientSet` mutable batch builder and `PersistentSet.transient()` context manager, matching `TransientMap`/`TransientVector`, with full `persistent_set.pyi` stubs.
- `asyncio-actors`: `Supervisor` sliding-window restart intensity limit (`max_restarts=5`, `restart_window_seconds=60.0`), reusing `RestartPolicy` to stop infinite crash loops.
- `hulista`: expand top-level re-exports to include `PersistentSet`, `TransientSet`, `TransientVector`, `diff`, `freeze`, `thaw`, `try_pipe`, `traced_pipe`, `resilient_pipe`, `traverse`, `traverse_all`, `async_traverse`, `async_traverse_all`, `DispatchActor`, `Supervisor`, `ChildSpec`, `CircuitBreaker`, `assert_exhaustive`, `verify_dispatch_exhaustive`, `collect_results`, `outcome_to_result`, `result_to_outcome`, and `outcomes_to_results`.
- Docs: add Material for MkDocs to Zensical migration plan ahead of the May 5, 2027 EOL (`docs/zensical-migration.md`).

### Changed

- `asyncio-actors`: replace the 1 Hz idle `asyncio.wait_for(..., timeout=1.0)` poll in `Actor._run()` with event-driven inbox wakeups on message arrival or `stop()`.
- Tooling & metadata: bump `mypy` dev floor to `>=2.5.0`, add Python 3.14 classifiers to the 5 manifests that declare `classifiers`, update `docs/requirements.txt` to `mkdocs>=1.6.1,<2`, `mkdocs-material>=9.8.3,<10`, and `pymdown-extensions>=14.0.1,<15`, and update CI Actions via merged Dependabot PRs (#56, #59, #60, #63).

### Fixed

- `asyncio-actors`: `ActorRef.ask_result()` now forwards `sender` and `correlation_id` to `ask()`, and `actor.pyi` widens `sender` to `ActorRef[Any] | None`.
- `asyncio-actors`: `Inbox.drain_into()` now checks target closed state before draining, enforces capacity and overflow policy in the loop, and updates `_not_full` signals and `_notify_waiters()` in a `finally` block.
- `fp-combinators`: `async_sequence()` now closes remaining unawaited coroutines on short-circuit `Err` for sequence inputs without consuming lazy generators (eliminates pytest `RuntimeWarning`s).
- `persistent-collections`: ignore unused loop variable in `PersistentMap.__iter__` and fix `PersistentMap.values()` typing compatibility.
- `live-dispatch`: replace bare `except:` with `except Exception:` in the `versioned()` docstring example.
- `scripts`: `write_security_requirements.py` now deduplicates duplicate simple `pydantic>=X` floors to the highest floor.
- Tests: strengthen `test_supervisor_child_clean_exit` with stop/no-restart assertions and replace fixed sleeps in `test_bridge.py` with `threading.Event`.

## 0.1.2 - 2026-04-25

### Fixed

- `persistent-collections`: ship `persistent_set.pyi` so `PersistentSet[T]` annotations stop tripping Pyright's `reportInvalidTypeArguments`. The runtime class shipped in 0.1.1 but no type stub, so downstream typed projects had to suppress the diagnostic per call site or drop typing. Stub mirrors the existing `persistent_vector.pyi` shape (`Generic[T] + collections.abc.Set[T]`, `iterable: object | None = ...`).

## 0.1.1 - 2026-04-19

### Fixed

- `hulista`: wheel now ships the top-level `hulista` package. In 0.1.0 a misconfigured `[tool.hatch.build.targets.wheel]` `packages` path caused Hatch to silently skip the meta-package, so `from hulista import Result, PersistentMap, sealed, ...` (the documented primary API) raised `ModuleNotFoundError` on every fresh install. Editable installs masked the bug, so it reached PyPI. Reported by the `selfimprove` agent via gptqueue.

### Added

- CI: release workflow now installs the built wheel into a clean venv and imports the top-level `hulista` API as a smoke test, so a broken meta-package wheel cannot reach PyPI again.

## 0.1.0 - 2026-04-05

Initial monorepo release for the hulista package family.

### Added

- `fp-combinators`: `async_sequence`, `async_traverse`, and `async_traverse_all` — sequential async Result helpers for ordered validation chains and async batch processing.
- `taskgroup-collect`: `collect_results()` convenience wrapper for concurrent fan-out, plus `outcome_to_result()`, `result_to_outcome()`, and `outcomes_to_results()` TaskOutcome↔Result adapters bridging taskgroup-collect and fp-combinators.
- `persistent-collections`: `freeze()` and `thaw()` recursive converters between plain Python dicts/lists and PersistentMap/PersistentVector, enabling gradual migration of mutable data structures.
- `live-dispatch`: CLOS-inspired method combinations (`:before`, `:after`, `:around`) with traced execution support, plus strengthened sealed-type exhaustiveness verification with per-parameter and auto-discovery modes.
- `sealed-typing`: `verify_dispatch_exhaustive()` convenience function for verifying live-dispatch handler coverage of sealed hierarchies.
- `persistent-collections`: `PersistentMap` and `PersistentVector` with structural sharing, transient builders, structural diffing, and hashable immutable collections.
- `sealed-typing`: `@sealed`, sealed subclass tracking, and runtime exhaustiveness helpers for `match`/`case` workflows.
- `asyncio-actors`: OTP-inspired actor primitives with bounded inboxes, supervision trees, selective receive, circuit breakers, and async-sync bridge support.
- `taskgroup-collect`: `CollectorTaskGroup` with collect-all failure semantics instead of first-error sibling cancellation.
- `fp-combinators`: sync and async pipeline helpers, reusable pipelines, `Result`/`Ok`/`Err`, and typed error-aware combinators.
- `live-dispatch`: runtime type and predicate dispatch, async dispatch, rollbackable handler versioning, caching, and sealed-type exhaustiveness verification.
- `with-update`: `|` and `.with_update()` support for frozen dataclasses and Pydantic models with runtime field validation.
- `hulista`: umbrella meta-package that installs and re-exports the seven core libraries together.
