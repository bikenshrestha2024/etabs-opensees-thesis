"""Study-scoped saved history browser tests; no OpenSees solver needed."""
import tempfile
import unittest
from pathlib import Path

from components.ui.history_inspection import (
    _filter_history_rows,
    _history_plot_groups,
    choose_default_history_scope,
    history_scope_name,
)


def test_grouped_history_uses_filtered_indices_and_sorted_labels():
    rows = [
        {"story": "B", "ux": "4"},
        {"story": "discard", "ux": "0"},
        {"story": "a", "ux": "4"},
        {"story": "B", "ux": "4.5"},
        {"ux": "4"},
        {"story": "B", "ux": "invalid"},
    ]
    filtered = _filter_history_rows(rows, "story", "All", " 4 ")
    assert filtered == [rows[i] for i in (0, 2, 3, 4)]
    assert _history_plot_groups(filtered, "story", True) == [
        ("", [3]), ("B", [0, 2]), ("a", [1]),
    ]
    assert _filter_history_rows(rows, "story", "B", "INVALID") == [rows[-1]]
    assert _history_plot_groups(rows, "story", False) == [(None, range(len(rows)))]


def test_grouping_matches_previous_scan_on_deterministic_inputs():
    import random

    rng = random.Random(31203)
    for _ in range(100):
        rows = [
            {"story": rng.choice(["A", "a", "B", "All", "", 3]),
             "ux": rng.choice(["1", "2", "NaN", "invalid"])}
            for _ in range(rng.randrange(80))
        ]
        if rows:
            rows[-1].pop("story")
        for group in (None, "story"):
            for selected in ("All", "A", "B", "", "missing"):
                for query in ("", " 2 ", "a", "INVALID"):
                    token = query.strip().casefold()
                    expected = [r for r in rows
                                if (selected == "All" or str(r.get(group, "")) == selected)
                                and (not token or any(token in str(v).casefold()
                                                     for v in r.values()))]
                    actual = _filter_history_rows(rows, group, selected, query)
                    assert actual == expected
                    assert all(a is b for a, b in zip(actual, expected))
                    labels = ({str(r.get(group, "")) for r in expected}
                              if group and selected == "All" else {None})
                    old = [(label, [i for i, r in enumerate(expected)
                                    if label is None or str(r.get(group, "")) == label])
                           for label in sorted(labels, key=str)]
                    new = [(label, list(indices)) for label, indices
                           in _history_plot_groups(actual, group, selected == "All")]
                    assert new == old


def _reference_envelope(x, y, max_points=4000):
    """Retain the previous index-array implementation as the exact oracle."""
    import numpy as np

    x = np.asarray(x, float)
    y = np.asarray(y, float)
    if len(x) <= max_points:
        return x, y
    ids = {0, len(x) - 1}
    for block in np.array_split(np.arange(len(x)), max(1, max_points // 2)):
        ids.add(int(block[np.argmin(y[block])]))
        ids.add(int(block[np.argmax(y[block])]))
    ids = sorted(ids)
    return x[ids], y[ids]


def test_envelope_avoids_full_index_allocation():
    import numpy as np
    from unittest.mock import patch
    from components.ui.history_inspection import envelope_points

    x = np.arange(10000, dtype=float)
    y = np.sin(x)
    expected = _reference_envelope(x, y)
    with patch.object(np, "arange", side_effect=AssertionError("full index allocation")):
        actual = envelope_points(x, y)
    assert all(a.tobytes() == b.tobytes() for a, b in zip(actual, expected))


def test_envelope_matches_original_extrema_ties_and_nonfinite_values():
    import numpy as np
    from components.ui.history_inspection import envelope_points

    rng = np.random.default_rng(12303)
    for i in range(300):
        n = int(rng.integers(1, 2000))
        budget = int(rng.integers(1, 180))
        y = rng.choice([0., -0., 1., -1., np.inf, -np.inf, np.nan], size=n)
        x = np.arange(n, dtype=float)
        if i % 2:
            x, y = x[::-1], y[::-1]
        expected = _reference_envelope(x, y, budget)
        actual = envelope_points(x, y, budget)
        assert all(a.tobytes() == b.tobytes() for a, b in zip(actual, expected))
    # Legacy shape and NumPy-integer budget paths retain existing behavior.
    for x, y, budget in (
        (np.arange(20).reshape(20, 1), np.arange(20).reshape(20, 1), 5),
        (np.arange(20), np.arange(20), np.int64(5)),
    ):
        expected = _reference_envelope(x, y, budget)
        actual = envelope_points(x, y, budget)
        assert all(a.tobytes() == b.tobytes() for a, b in zip(actual, expected))


class HistoryScopeTests(unittest.TestCase):
    def test_prefers_lth_in_mixed_results_without_mixing_nonlinear(self):
        scopes = [
            "Gravity_Results",
            "EXPLORATORY_FRAME_NL_20261112",
            "LTH_ULS_Trial_20261112_155716",
        ]
        selected = choose_default_history_scope(scopes)
        self.assertEqual(selected, "LTH_ULS_Trial_20261112_155716")

    def test_explicit_user_scope_persists(self):
        scopes = ["LTH_ULS_Trial", "EXPLORATORY_FRAME_NL"]
        self.assertEqual(
            choose_default_history_scope(scopes, "EXPLORATORY_FRAME_NL"),
            "EXPLORATORY_FRAME_NL",
        )

    def test_explicit_mixed_scope_survives_refresh(self):
        scopes = ["LTH_ULS_Trial", "EXPLORATORY_FRAME_NL"]
        self.assertEqual(
            choose_default_history_scope(scopes, "All analyses (mixed)"),
            "All analyses (mixed)",
        )

    def test_current_folder_with_saved_history_is_selected(self):
        self.assertEqual(
            choose_default_history_scope(["(This directory)", "record_inputs"]),
            "(This directory)",
        )

    def test_multiple_non_lth_scopes_are_explicitly_mixed_only_by_user(self):
        self.assertEqual(
            choose_default_history_scope(["EXPLORATORY_X", "EXPLORATORY_Y"]),
            "All analyses (mixed)",
        )

    def test_scope_uses_top_level_folder_and_direct_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(
                history_scope_name(root, root / "LTH_ULS" / "Analysis" / "run_history.csv"),
                "LTH_ULS",
            )
            self.assertEqual(
                history_scope_name(root, root / "run_history.csv"),
                "(This directory)",
            )


if __name__ == "__main__":
    unittest.main()
