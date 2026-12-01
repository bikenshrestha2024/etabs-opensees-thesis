"""Regression for stable synchronous gravity-detail selection."""
from itertools import product
from components.gravity.load_review import _select_source_rows


class Control:
    def __init__(self, value):
        self.value = value
        self.reads = 0

    def get(self):
        self.reads += 1
        return self.value


def test_filter_snapshot_retains_order_identity_and_signed_totals():
    rows = [
        dict(storey=1, load_class="DL", classification="beam", pattern="Dead",
             unfactored_kN=1e16, applied_kN=1e16),
        dict(storey=1, load_class="DL", classification="beam", pattern="Dead",
             unfactored_kN=-1e16, applied_kN=-1e16),
        dict(storey=1, load_class="DL", classification="beam", pattern="Dead",
             unfactored_kN=0.125, applied_kN=0.25),
        dict(storey=2, load_class="LL", classification="shell", pattern="Live",
             unfactored_kN=3.5, applied_kN=-3.5),
    ]
    keys = ("storey", "load_class", "classification", "pattern")
    for values in product(("All", "1", "2", "missing"),
                          ("All", "DL", "LL"), ("All", "beam", "shell"),
                          ("All", "Dead", "Live")):
        filters = dict(zip(keys, values))
        controls = {k: Control(v) for k, v in filters.items()}
        expected = [r for r in rows if all(v == "All" or str(r[k]) == v
                                            for k, v in filters.items())]
        actual = _select_source_rows(rows, controls)
        assert actual == expected
        assert all(a is b for a, b in zip(actual, expected))
        assert all(c.reads == 1 for c in controls.values())
        for field in ("unfactored_kN", "applied_kN"):
            assert sum(r[field] for r in actual) == sum(r[field] for r in expected)


def test_empty_rows_and_inactive_filters_do_not_read_row_fields():
    controls = {"missing": Control("All")}
    rows = [{}]
    assert _select_source_rows(rows, controls) == rows
    assert _select_source_rows([], {"missing": Control("x")}) == []
