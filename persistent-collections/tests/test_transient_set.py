"""Tests for TransientSet batch builder."""
from __future__ import annotations

import pytest

from persistent_collections import PersistentSet, TransientSet


def test_transient_set_basic_operations() -> None:
    t = TransientSet()
    t.add("a")
    t.add("b")
    t.add("a")  # duplicate
    assert len(t) == 2
    assert "a" in t
    assert "c" not in t
    assert set(t) == {"a", "b"}

    t.discard("missing")  # no-op
    t.discard("a")
    assert len(t) == 1
    assert "a" not in t

    t.remove("b")
    assert len(t) == 0
    with pytest.raises(KeyError):
        t.remove("b")

    s = t.persistent()
    assert s == PersistentSet()


def test_transient_set_from_persistent_preserves_original() -> None:
    base = PersistentSet([1, 2, 3])
    with base.transient() as t:
        t.add(4)
        t.discard(2)
        updated = t.persistent()

    assert base == PersistentSet([1, 2, 3])
    assert updated == PersistentSet([1, 3, 4])


def test_transient_set_frozen_guards() -> None:
    t = PersistentSet([1]).transient()
    result = t.persistent()
    assert result == PersistentSet([1])
    with pytest.raises(RuntimeError, match="frozen"):
        t.add(2)
    with pytest.raises(RuntimeError, match="frozen"):
        t.discard(1)
    with pytest.raises(RuntimeError, match="frozen"):
        t.remove(1)


def test_transient_set_context_manager_freezes_on_exit() -> None:
    with PersistentSet(["x"]).transient() as t:
        t.add("y")
    with pytest.raises(RuntimeError, match="frozen"):
        t.add("z")
