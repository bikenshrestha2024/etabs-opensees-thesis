"""Critical gravity end-action selection regression; not native force acceptance."""
import json
import random

from components.ui import plot_utilities as plots


def test_critical_action_selection_exact_and_reused(monkeypatch):
    rng = random.Random(8317)
    pairs = [("i", "j", "axial", "kN"), ("k", "l", "moment", "kNm")]
    builtin_sorted = sorted
    calls = []

    def counted_sorted(*args, **kwargs):
        calls.append(1)
        return builtin_sorted(*args, **kwargs)

    monkeypatch.setattr(plots, "sorted", counted_sorted, raising=False)
    for _ in range(200):
        records = [
            dict(tag=n, **{field: rng.choice([
                0., -0., 1., -1., float("nan"), float("inf"),
                float("-inf"), rng.uniform(-100, 100)])
                for pair in pairs for field in pair[:2]})
            for n in range(rng.randrange(100))
        ]
        cache = {}
        calls.clear()
        for pair in pairs:
            expected = builtin_sorted(
                records, key=lambda q: max(abs(q[pair[0]]), abs(q[pair[1]])),
                reverse=True)[:24]
            actual = plots._critical_action_rows(records, pair, cache)
            assert json.dumps(actual) == json.dumps(expected)
            assert len(actual) == len(expected)
            assert all(a is b for a, b in zip(actual, expected))
            assert plots._critical_action_rows(records, pair, cache) is actual
        assert len(calls) == len(pairs)


def test_new_report_has_fresh_rankings_and_stable_ties():
    pair = ("i", "j", "axial", "kN")
    records = [{"tag": n, "i": 1., "j": -1.} for n in range(30)]
    before = plots._critical_action_rows(records, pair, {})
    assert [r["tag"] for r in before] == list(range(24))
    records[-1]["j"] = -100.
    after = plots._critical_action_rows(records, pair, {})
    assert after[0] is records[-1]
    assert [r["tag"] for r in after[1:]] == list(range(23))
    assert plots._critical_action_rows([], pair, {}) == []
