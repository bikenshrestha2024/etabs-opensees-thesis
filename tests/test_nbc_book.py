"""Regression tests for Form 47. [REF docs/source/tests/test_nbc_book.py.md]"""
import math

import pytest

from components.ui import nbc_book as book


def test_snapshot_is_checked_before_decode(tmp_path, monkeypatch):
    (tmp_path / "Manifest.json").write_bytes((book.STORE / "Manifest.json").read_bytes())
    (tmp_path / "M0.json.gz").write_bytes(b"wrong")
    monkeypatch.setattr(book, "STORE", tmp_path)
    with pytest.raises(ValueError, match="Incomplete"):
        book.linear("M0")
    with pytest.raises(ValueError, match="Unknown"):
        book.linear("../M0")


@pytest.mark.parametrize("layout", book.LAYOUTS)
def test_recompute_weight_rayleigh_cap_and_esm(layout):
    t = book.linear(layout)
    assert len(t["Seismic weights"]) == 25
    active = sum(r["W (kN)"] for r in t["Seismic weights"])
    for p in t["Periods"]:
        def matching(row):
            return all(row[k] == p[k] for k in ("Axis", "State"))
        steps = list(filter(matching, t["Rayleigh steps"]))
        assert len(steps) == 25
        ratio = sum(r["W d² (kN m²)"] for r in steps) / sum(r["F d (kN m)"] for r in steps)
        tr = 2 * math.pi * math.sqrt(ratio / 9.81)
        assert tr == pytest.approx(p["Rayleigh (s)"])
        assert min(tr, 1.25 * p["Empirical (s)"]) == pytest.approx(p["Adopted (s)"])
        factors, = filter(matching, t["ESM factors"])
        assert sum(r["Force (kN)"] for r in filter(matching, t["ESM storeys"])) == pytest.approx(active * factors["Cd"])


def test_windows_do_not_become_acceptance_and_revisions_stay_distinct():
    data = book.sizes.read(book.sizes.FOLDER)
    joined = book.evidence(data)
    found = []
    for m in book.LAYOUTS:
        t = book.nonlinear(m, data, joined)
        assert all(r["Acceptance"] == "Open" for r in t["NLTHA windows"])
        assert sum(r["Windows"] for r in t["Motion coverage"]) == len(t["NLTHA windows"])
        assert all(r["Suite evaluation"].startswith("Open") for r in t["Motion coverage"])
        assert all(len({r["Member"] for r in t["Member limits"] if r["Bars"] == w["Bars"]}) == 9
                   for w in t["NLTHA windows"])
        if m == "M0":
            assert not t["FVD demand"]
            chi = [r for r in t["Motion coverage"] if r["Earthquake"] == "Chi-Chi"]
            assert {r["Bars"] for r in chi} == {"earlier", "latest"}
        if m == "M2":
            assert any("Hector Mine YX" in r["Interval"] and r["Comparison"] == "Coupling transfer"
                       and r["Reference ratio"] == pytest.approx(1.14728, abs=.00001) for r in t["Transfer review"])
        found.extend(t["NLTHA checks"])
    assert len(found) == len(data["Checks"])
    assert any(r["Arithmetic"] == "Summary only" and r["Division"] is None for r in found)
    assert any(r["Key"] == "axial_use" and r["Arithmetic"] == "Matches" for r in found)
    for r in found:
        if r["Arithmetic"] == "Matches":
            assert r["Demand"] / r["Limit"] == pytest.approx(r["D/C"], abs=5.01e-6)


def test_view_all_chapters():
    tk = pytest.importorskip("tkinter")
    pytest.importorskip("matplotlib")
    from components.ui import nbc_view
    try:
        win = tk.Tk()
    except tk.TclError as error:
        pytest.skip(str(error))
    try:
        win.withdraw()
        view = nbc_view.Viewer(win)
        assert "Member limits" in view.tables and "Acceptance guide" in view.tables
        view.layout.set("M2")
        view.load()
        for name in view.tables:
            view.section.set(name)
            view.reset()
            assert len(view.rows) == len(view.grid.get_children())
            assert view.fig.axes
        win.update_idletasks()
    finally:
        win.destroy()
