"""Regression tests for Form 47. [REF docs/source/tests/test_nbc_book.py.md]"""
import math
from collections import Counter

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
    derived = book._reconcile(t)
    audit = derived["Calculation audit"]
    assert len(audit) == 12
    assert all(r["Arithmetic"] == "Matches" and r["Force factor"] >= 1 for r in audit)
    assert len(derived["System benchmark"]) == 4
    for r in derived["System benchmark"]:
        assert r["W (kN)"] == pytest.approx(active)
        factor = 3.5 * 1.4 / (3.0 * 1.3) if r["State"] == "ULS" else 1.2 / 1.15
        assert r["Wall V (kN)"] == pytest.approx(r["Dual V (kN)"] * factor)
        assert r["Change (%)"] == pytest.approx((factor - 1) * 100)


def test_arithmetic_flags_edited_cases_and_rejects_duplicate_floors():
    t = book.linear("M0")
    t["MRSM scaling"][0]["Displacement factor"] = 1.2
    audit = book._reconcile(t)["Calculation audit"]
    assert [r["Arithmetic"] for r in audit].count("Inspect") == 1
    t["Rayleigh steps"][1]["Storey"] = t["Rayleigh steps"][0]["Storey"]
    with pytest.raises(ValueError, match="Incomplete Rayleigh"):
        book._reconcile(t)


def test_updated_m3_rejects_a_mismatched_publication():
    data = book.sizes.read(book.sizes.FOLDER)
    row, = (r for r in data["Response"] if r["run"] == "OutriggerBeamsT3_M3_Hector-Mine_YX_ULS_2")
    row["bars"] = "earlier"
    with pytest.raises(ValueError, match="identity changed"):
        book._recorders(data)


def test_queue_assignment_and_paired_identity():
    data = book.sizes.read(book.sizes.FOLDER)
    jobs, settings, files = book._job_tables(data)
    assert {j["tag"] for j in jobs.values()} == set(book.SCHEDULES)
    assert all(r["latest"] == r["paired"] or r["item"] == "Bars" for r in settings)
    hinges = [r for r in settings if (r["group"], r["item"]) == ("Coupling beams", "Model")]
    assert {r["layout"] for r in hinges} == set(book.LAYOUTS)
    assert all(r["latest"] == "one midspan shear hinge per beam, pinching option TESTED" for r in hinges)
    # This published split requires the layout and part as well as the earthquake.
    name = "OutriggerBeamsT3_{}_Hector-Mine_XY_ULS_2"
    line, paired = jobs[name.format("M3")], jobs[name.format("M4")]
    assert line["tag"] == "latest" and paired["tag"] == "paired"
    assert book.bar_label("latest") == "Line bars"
    def probe(tag):
        return dict(table=book.TABLES[tag], model=files["M4","Model"][tag], design=files["M4","Bars"][tag])
    assert book._installed(paired, probe("paired"), files) == "paired"
    for bad in (probe("latest"), dict(probe("paired"), design=probe("latest")["design"])):
        with pytest.raises(ValueError, match="differs from its job"):
            book._installed(paired, bad, files)


def test_queue_plan_rejects_a_swapped_setup(monkeypatch):
    rows = book.sizes._rows
    def changed(path):
        values = rows(path)
        if path.name == "Queue.csv":
            paired = next(r for r in values if r["bars"] == "paired")
            paired["setup_sha256"] = book.SETUPS["latest"]
        return values
    monkeypatch.setattr(book.sizes, "_rows", changed)
    with pytest.raises(ValueError, match="setup"):
        book._job_tables({"Response":[]})


def test_section_rows_with_missing_pair_or_pending_schedule():
    from components.ui import section58
    data = book.sizes.read(book.sizes.FOLDER)
    source = next(r for r in data["Response"] if r["run"] == "OutriggerBeamsT3_M5_Northridge_YX_ULS_1")
    raw = [r for r in data["Sections"] if r["run"] == source["run"]]
    meta = {"Interval": "Northridge YX", "Bars": "unverified"}
    case = {"Response": [source], "Sections": raw}
    verified = section58.verified(case)[source["run"]]
    fake = {name: {"Reference ratio": 9} for name in ("Plate N-M-V", "Coupling transfer")}
    pending = list(book._section_rows(source, meta, verified, fake, {}))
    assert all(r["Evidence"] == "Pending schedule" and r["Transfer peak"] is None for r in pending)
    assert section58.verified(dict(case, Sections=raw[:1])) == {}
    empty = list(book._section_rows(source, meta, {}, fake, {}))
    assert all(r["Evidence"] == "Pending pair" and r["Reference ratio"] is None
               and r["Earlier peak"] is None and r["N (kN)"] is None for r in empty)
    with pytest.raises(ValueError, match="identity mismatch"):
        section58.verified(dict(case, Sections=[dict(raw[0], direction="XY"), raw[1]]))
    installed = dict(meta, Bars="latest")
    incomplete = list(book._section_rows(source, installed, verified, {}, {}))
    wall, = (r for r in incomplete if r["N positive"] == "Compression")
    assert wall["Evidence"] == "Pending wall envelope"
    assert wall["Reference ratio"] is None and wall["Local time (s)"] is None
    # A different pier and clock govern the corrected strength. Never carry over legacy forces.
    replacement = {"Model Fy D/C": 1.02, "Model pier": "test pier", "Model time (s)": .9,
                   "Model N (kN)": 100., "Model M (kNm)": -90., "Model V (kN)": 1.}
    corrected = list(book._section_rows(source, installed, verified, {}, {}, replacement))
    result, = (r for r in corrected if r["N positive"] == "Compression")
    assert (result["Location"], result["Local time (s)"], result["Reference ratio"]) == ("test pier", .9, 1.02)
    assert result["Earlier peak"] == verified["wall_section"]["beside"]


def test_windows_do_not_become_acceptance_and_revisions_stay_distinct():
    data = book.sizes.read(book.sizes.FOLDER)
    joined = book.evidence(data)
    found = []
    schedules = Counter()
    crossings = {}
    for m in book.LAYOUTS:
        t = book.nonlinear(m, data, joined)
        assert all(r["Acceptance"] == "Open" for r in t["NLTHA windows"])
        matched = [r for r in t["NLTHA windows"] if r["Bars"] in book.SCHEDULES]
        assert sum(r["Evidence"] == "Installed" for r in t["Run plan"]) == len(matched)
        assert all(r["Setup SHA256"] or r["Order"] is None for r in t["Run plan"])
        assert all(r["Bars"] != "latest" for r in book.displayed(t["NLTHA windows"]))
        schedules.update(r["Bars"] for r in matched)
        assert sum(r["Windows"] for r in t["Motion coverage"]) == len(matched)
        assert all(r["Suite evaluation"].startswith("Open") for r in t["Motion coverage"])
        assert all(len({r["Member"] for r in t["Member limits"] if r["Bars"] == w["Bars"]}) == 9
                   for w in matched)
        assert len(t["Native strains"]) == 6 * len(matched)
        assert all(r["Locations"] == (100 if r["Comparison"] == "Coupling transfer" else 225)
                   for r in t["Transfer review"] if r["Bars"] in book.SCHEDULES)
        assert len(t["Section comparisons"]) == len(book.SECTIONS) * len(t["NLTHA windows"])
        assert len(t["Wall envelopes"]) == len(t["NLTHA windows"])
        for r in t["Wall envelopes"]:
            if r["Evidence"] == "Matched":
                corrected = joined[7][r["Run"]]
                for k in ("Expected D/C", "Model Fy D/C", "Reduced Fy D/C", "Model pier", "Model time (s)"):
                    assert r[k] == corrected[k]
            elif r["Evidence"] == "Pending wall envelope":
                assert r["Model Fy D/C"] is None
        for r in t["Section comparisons"]:
            if r["Evidence"] == "Matched":
                assert r["Bars"] in book.SCHEDULES
                assert r["Reference ratio"] >= 0 and r["Transfer peak"] is not None
                if r["N positive"] == "Tension":
                    assert r["Reference ratio"] <= r["Earlier peak"] + 1e-5
            if r["Bars"] == "unverified":
                assert r["Transfer peak"] is None
        for r in t["Native strains"]:
            assert r["Reference ratio"] == pytest.approx(r["Compression"] / r["Limit"])
            if r["Region"] == "Beam cover" and r["Reference ratio"] >= 1:
                crossings[m, r["Location"]] = r["Reference ratio"]
        if m == "M0":
            assert not t["FVD demand"]
            chi = [r for r in t["Motion coverage"] if r["Earthquake"] == "Chi-Chi"]
            assert {r["Bars"] for r in chi} == {"earlier", "latest"}
            wall, = (r for r in t["Section comparisons"] if r["Run"] == "OutriggerBeamsT3_M0_Hector-Mine_YX_ULS_1"
                     and r["N positive"] == "Compression")
            assert wall["Earlier peak"] == pytest.approx(.8582)
            assert wall["Transfer peak"] == pytest.approx(.863735)
            assert wall["Transfer time (s)"] == pytest.approx(1.81)
        if m == "M2":
            assert any("Hector Mine YX" in r["Interval"] and r["Comparison"] == "Coupling transfer"
                       and r["Reference ratio"] == pytest.approx(1.14728, abs=.00001) for r in t["Transfer review"])
        if m == "M3":
            m3, = (r for r in matched if r["Run"] == "OutriggerBeamsT3_M3_Hector-Mine_YX_ULS_2")
            assert m3["Bars"] == "latest" and m3["D/C"] == pytest.approx(.5624)
            assert max(r["Reference ratio"] for r in t["Transfer review"] if r["Comparison"] == "Net RC"
                       and r["Bars"] == "original") == pytest.approx(1.70484, abs=.000005)
        if m == "M5":
            wall, = (r for r in t["Section comparisons"] if r["Run"] == "OutriggerBeamsT3_M5_Northridge_XY_ULS_1"
                     and r["N positive"] == "Compression")
            assert (wall["Earlier peak"], wall["Project D/C"]) == pytest.approx((1.21644,.39573))
            assert wall["Reference ratio"] == joined[7].get(wall["Run"], {}).get("Model Fy D/C")
            assert wall["Reference ratio"] == pytest.approx(1.05748, abs=.000005)
            assert "345 MPa" in book.section_summary(t)
            signed, = (r for r in t["Section comparisons"] if r["Run"] == "OutriggerBeamsT3_M5_Northridge_YX_ULS_1"
                       and r["N positive"] == "Tension")
            assert signed["Location"] == "722" and signed["Transfer location"] == "836"
            assert (signed["Reference ratio"],signed["N (kN)"],signed["Project D/C"]) == pytest.approx((1.16780,1763.9,.24408))
        found.extend(t["NLTHA checks"])
    assert schedules == Counter(r["bar_id"] for r in joined[5].values())
    for key in ("wall_shear_pier", "wall_shear_storey", "wall_concrete_share"):
        samples = [r for r in found if r["Key"] == key and r["Demand"] is not None]
        assert samples
        unit = "MPa on the net area" if key == "wall_concrete_share" else "MPa on gross wall area"
        assert all(r["Unit"] == unit and r["Arithmetic"] == "Matches" for r in samples)
    for beam, value in (("287",1.04009),("641",1.00268),("321",1.06819)):
        assert crossings["M1",beam] == pytest.approx(value, abs=.000005)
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
