from __future__ import annotations

from persistent_collections import PersistentMap, PersistentSet, PersistentVector


def test_persistent_map_set_chain(benchmark) -> None:
    def build_map() -> PersistentMap[int, int]:
        m: PersistentMap[int, int] = PersistentMap()
        for i in range(128):
            m = m.set(i, i)
        return m

    result = benchmark(build_map)
    assert len(result) == 128


def test_persistent_vector_iteration(benchmark) -> None:
    vector = PersistentVector(range(1024))
    total = benchmark(lambda: sum(vector))
    assert total == sum(range(1024))


def test_persistent_set_transient_batch(benchmark) -> None:
    def build_set() -> PersistentSet[int]:
        with PersistentSet().transient() as t:
            for i in range(256):
                t.add(i)
            return t.persistent()

    result = benchmark(build_set)
    assert len(result) == 256
