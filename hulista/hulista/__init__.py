"""hulista — Functional, immutable, concurrent Python: all batteries included.

Re-exports the primary public APIs from all seven hulista packages.
"""

# Persistent collections
from persistent_collections import (
    PersistentMap,
    PersistentSet,
    PersistentVector,
    TransientMap,
    TransientSet,
    TransientVector,
    diff,
    freeze,
    thaw,
)

# FP combinators
from fp_combinators import (
    Err,
    Ok,
    Result,
    async_pipe,
    async_traverse,
    async_traverse_all,
    async_try_pipe,
    pipe,
    resilient_pipe,
    traced_pipe,
    traverse,
    traverse_all,
    try_pipe,
)

# Actors
from asyncio_actors import (
    Actor,
    ActorRef,
    ActorSystem,
    ChildSpec,
    CircuitBreaker,
    DispatchActor,
    Supervisor,
)

# Dispatch
from live_dispatch import Dispatcher

# Sealed typing
from sealed_typing import (
    assert_exhaustive,
    sealed,
    sealed_subclasses,
    verify_dispatch_exhaustive,
)

# Task groups
from taskgroup_collect import (
    CollectorTaskGroup,
    collect_results,
    outcome_to_result,
    outcomes_to_results,
    result_to_outcome,
)

# Updatable records
from with_update import updatable, with_update

__version__ = "0.3.0"

__all__ = [
    # persistent-collections
    "PersistentMap",
    "PersistentSet",
    "PersistentVector",
    "TransientMap",
    "TransientSet",
    "TransientVector",
    "diff",
    "freeze",
    "thaw",
    # fp-combinators
    "Result",
    "Ok",
    "Err",
    "pipe",
    "try_pipe",
    "traced_pipe",
    "resilient_pipe",
    "traverse",
    "traverse_all",
    "async_pipe",
    "async_try_pipe",
    "async_traverse",
    "async_traverse_all",
    # asyncio-actors
    "Actor",
    "ActorRef",
    "ActorSystem",
    "DispatchActor",
    "Supervisor",
    "ChildSpec",
    "CircuitBreaker",
    # live-dispatch
    "Dispatcher",
    # sealed-typing
    "sealed",
    "sealed_subclasses",
    "assert_exhaustive",
    "verify_dispatch_exhaustive",
    # taskgroup-collect
    "CollectorTaskGroup",
    "collect_results",
    "outcome_to_result",
    "result_to_outcome",
    "outcomes_to_results",
    # with-update
    "updatable",
    "with_update",
    # version
    "__version__",
]
