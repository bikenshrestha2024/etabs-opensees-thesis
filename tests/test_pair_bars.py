"""A second bar beside the first vertical bars of every wall end at a door, and other bars in four beams above braces. [REF docs/validation/20270102_PAIR_BARS/README.md]"""
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "docs/validation/20270102_PAIR_BARS"
BEFORE = ROOT / "docs/validation/20261231_BEAM_BARS/Tables"
area = lambda d: math.pi * d * d / 4


@pytest.fixture(scope="module")
def script():
    spec = importlib.util.spec_from_file_location("pair_bars", HERE / "pair_bars.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def walls(folder):
    return {w["pier"]: w for w in json.loads((folder / "WallAndHeader.json").read_bytes())["walls"]}


def steel(w, part):
    """Vertical steel of both ends or of the middle part in mm2, as the model and the design count it."""
    zone = w["end_zone_mm"]
    return w["thickness_mm"] * (2 * zone * w["end_ratio"] if part == "ends" else (w["length_mm"] - 2 * zone) * w["web_ratio"])


def test_the_bars_cut_by_a_door_stand_beside_it():
    """Half of the vertical bars that a 2 m door cuts stands on each side of it. [REF NBC105-2025 Annex A §5.6(2)(a), printed p. 79]"""
    old, new = walls(BEFORE), walls(HERE / "Tables")
    for name, w in new.items():
        more = steel(w, "ends") + steel(w, "middle") - steel(old[name], "ends") - steel(old[name], "middle")
        if name.startswith("Y"):
            assert w == old[name]                                   # no door in the walls along Y
            continue
        size, pitch = w["web_bars"]
        cut = 2 * math.floor(2000 / pitch) * area(size)             # both faces
        assert more / 2 >= cut / 2 and w["pair_bars"] == [7, size]
        assert more == pytest.approx(2 * 2 * 7 * area(size), rel=1e-9)


def test_only_the_vertical_bars_of_the_x_walls_change():
    old, new = (json.loads((f / "WallAndHeader.json").read_bytes()) for f in (BEFORE, HERE / "Tables"))
    assert {k: v for k, v in new.items() if k != "walls"} == {k: v for k, v in old.items() if k != "walls"}
    for a, b in zip(old["walls"], new["walls"], strict=True):
        assert {k for k in b if a.get(k) != b[k]} == (set() if a["pier"].startswith("Y") else {"end_ratio", "web_ratio", "pair_bars"})


def test_the_wall_ends_stay_below_the_steel_limits():
    """6 % in a boundary element, counted on the concrete beside the plate. [REF NBC105-2025 Annex A §5.3(4), printed p. 78]"""
    for w in walls(HERE / "Tables").values():
        plate = 55. if w["z_m"] < 19.9 else 36.
        beside = w["thickness_mm"] - plate
        assert steel(w, "ends") / (2 * w["end_zone_mm"] * beside) < .045 and (steel(w, "ends") + steel(w, "middle")) / (w["length_mm"] * beside) < .04


def test_four_beams_get_thicker_face_bars_and_thinner_side_bars(script):
    tables = []
    for folder in (BEFORE, HERE / "Tables"):
        held = {r["id"]: r for r in rows(folder / "Sections.csv")}
        tables.append({(p["kind"], p["member"], p["zone"]): held[p["matched_id"]] for p in rows(folder / "Map.csv")})
    old, new = tables
    assert list(old) == list(new) and {k[1] for k in new if new[k]["id"] != old[k]["id"]} == set(script.BEAMS) == {"287", "295", "321", "331"}
    for key in (k for k in new if k[1] in script.BEAMS and k[0] == "BEAM"):
        a, b = (sorted((z, y, math.sqrt(4 * s / math.pi)) for y, z, s in json.loads(t[key]["fibres_y_z_mm_area_mm2"])) for t in (old, new))
        assert len(a) == len(b) == 28
        assert {round(d) for *_, d in b[:8] + b[-8:]} == {36} and {round(d) for *_, d in b[8:-8]} == {20}
        for face in (slice(None, 8), slice(-8, None)):              # the same cover outside the bars, and the same stirrup legs
            assert max(abs(z) + d / 2 for z, _, d in a[face]) == pytest.approx(max(abs(z) + d / 2 for z, _, d in b[face]), abs=.01)
        assert all(old[key][k] == new[key][k] for k in ("width_mm", "depth_mm", "link_mm", "pitch_mm", "legs_y", "legs_z", "cover_mm"))


def test_the_saved_tables_come_from_the_script(script, tmp_path):
    script.write(tmp_path)
    for name in ("Map.csv", "Sections.csv", "WallAndHeader.json", "Digest.json"):
        assert (tmp_path / name).read_bytes() == (HERE / "Tables" / name).read_bytes().replace(b"\r\n", b"\n"), name
    digest = json.loads((tmp_path / "Digest.json").read_bytes())
    assert digest == {n: hashlib.sha256((tmp_path / n).read_bytes()).hexdigest() for n in digest}


def test_the_curve_keeps_the_second_bars_at_the_wall_end():
    """The same steel gives more bending strength at the ends than in the middle of the wall."""
    from components.ui.section58 import wall_curve

    w = dict(walls(HERE / "Tables")["X12_Z0-2.5_X16-18"], plate_mm=55.)
    w["vertical_steel_mm2"] = steel(w, "ends") + steel(w, "middle")
    inner = dict(w, end_ratio=walls(BEFORE)["X12_Z0-2.5_X16-18"]["end_ratio"])
    assert max(wall_curve(w, 51.4)[1]) > 1.005 * max(wall_curve(inner, 51.4)[1])


def test_the_whole_wall_counts_every_bar_of_the_wall_end():
    """The end bars with their second bars carry the strongest pull of the runs at the specified strength of the plate: M5 Northridge XY, 40,701 kN and 10,264 kNm."""
    from components.ui.section58 import wall_curve

    spec = importlib.util.spec_from_file_location("real_sections", ROOT / "docs/validation/20261231_FINAL_RUNS/real_sections.py")
    sections = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sections)
    use = {}
    for name, folder in (("before", BEFORE), ("now", HERE / "Tables")):
        w = dict(walls(folder)["X12_Z0-2.5_X16-18"], plate_mm=55.)
        w["vertical_steel_mm2"] = steel(w, "ends") + steel(w, "middle")
        use[name] = float(sections.wall_use(wall_curve(w, 51.4), [-40701.3], [-10263.6])[0])
    assert use["before"] == pytest.approx(1.057, abs=.002) and use["now"] < .95


# --- runs with the third set, from Kobe on ---

def _root(tmp_path):
    for name in (".", "Line_Bars", "Pair_Bars"):
        (tmp_path / name).mkdir(exist_ok=True)
        (tmp_path / name / "Setup.json").write_text(json.dumps(dict(set=name, events=["Kobe"])))
    return {name: hashlib.sha256((tmp_path / name / "Setup.json").read_bytes()).hexdigest() for name in (".", "Line_Bars", "Pair_Bars")}


def test_a_run_names_the_third_set_by_its_setup_file(tmp_path):
    """The reports read the bars of a run back from the setup file that its identity names."""
    from components.nonlinear_time_history import bar_pack

    made = _root(tmp_path)
    for place, name in ((".", "first"), ("Line_Bars", "second"), ("Pair_Bars", "third")):
        run = tmp_path / "Runs" / name / "run"
        run.mkdir(parents=True)
        (run.parent / "Identity.json").write_text(json.dumps(dict(setup_sha256=made[place])))
        assert bar_pack.bar_set(run) == name and bar_pack.setup_folder(tmp_path, made[place]) == tmp_path / place
    assert bar_pack.NAMES == dict(first="earlier", second="latest", third="paired")


def test_repeat_uses_the_receipt_not_its_folder_name(tmp_path):
    import pytest
    from components.nonlinear_time_history import bar_pack

    made = _root(tmp_path)
    folder = tmp_path / "Proof/Runs/M5/run"
    folder.mkdir(parents=True)
    receipt = folder.parent / "Identity.json"
    for key,name in [("Pair_Bars","third"),("Line_Bars","second")]:
        receipt.write_text(json.dumps(dict(setup_sha256=made[key])))
        assert bar_pack.bar_set(folder) == name
    receipt.write_text(json.dumps(dict(setup_sha256="0"*64)))
    with pytest.raises(ValueError,match="schedule"):
        bar_pack.bar_set(folder)


def test_the_queue_names_the_bars_that_a_waiting_run_will_take(tmp_path):
    from components.ui import run_queue

    _root(tmp_path)
    row = lambda event: dict(name="x_" + event, state="WAITING", event=event, layout="M0", orientation="XY", part=1)
    assert run_queue.bars(tmp_path, row("Hector Mine")) == "latest" and run_queue.bars(tmp_path, row("Kobe")) == "paired"
    (tmp_path / "Pair_Bars/Setup.json").unlink()
    assert run_queue.bars(tmp_path, row("Kobe")) == "latest"


def test_the_results_know_all_three_sets():
    from components.ui import size_results

    assert size_results.SETS == ("earlier", "new", "paired") and [size_results.bar_name(v) for v in size_results.SETS] == ["earlier", "latest", "paired"]


def test_the_member_details_show_the_second_bars():
    """The drawings and the lists of a member follow the bars of new runs. The two older sets stay readable for finished runs."""
    from components.nbc105 import member_details as details

    assert list(details.SCHEDULES) == ["earlier", "latest", "paired"] and details.BARS == details.SCHEDULES["paired"]
    beam = next(m for m in details.members("M1", "Beam", 13) if m["member"] == "321")
    assert details.bar_text(details.scheduled(beam, "START", "latest"))["top"] == "8Ø32"
    assert details.bar_text(details.scheduled(beam, "START", "paired"))["top"] == "8Ø36" == details.bar_text(details.sections()[details.section_of(beam)])["top"]
    pier = next(m for m in details.members("M1", "Shear wall", 1) if m["member"] == "X12_Z0-2.5_X16-18")
    texts = {(a, b): c for a, b, c in details.rows(pier)}
    assert texts["Bars", "Second bars, each end"] == "7Ø25 on each face, beside the first seven vertical bars, NBC 105:2025 Annex A §5.6(2)(a), p. 79"
    other = next(m for m in details.members("M1", "Shear wall", 1) if m["member"].startswith("Y"))
    assert ("Bars", "Second bars, each end") not in {(a, b): c for a, b, c in details.rows(other)}


def test_the_second_bars_stand_beside_the_first_with_room_for_concrete():
    from components.nbc105 import member_details as details

    for name, piece in ((m["member"], m) for m in details.members("M1", "Shear wall", 1) if m["member"].startswith("X")):
        places = details.second_bars(piece)
        wall = details.wall(name)
        assert len(places) == 28 and all(0 < x < wall["length_mm"] for x, _, _ in places)
        row = sorted((x, d) for x, y, d in details.face_bars(piece) if y > 0)
        gaps = [b - a - (d + e) / 2 for (a, d), (b, e) in zip(row, row[1:])]
        between = [g for g in gaps if g > 1e-6]                               # the two bars of a pair touch each other
        assert min(gaps) > -1e-6 and len(gaps) - len(between) == 14, name
        assert min(between) >= math.hypot(wall["end_bars"][1], wall["web_bars"][0]), name                # one bar with the area of the pair


def test_the_reports_say_what_decides_when_a_comparison_stands_above_one():
    import sys

    sys.path.insert(0, str(ROOT / "docs/validation/20261231_FINAL_RUNS"))
    import size_report
    from components.validation import check_sources

    rows = size_report.readings()
    assert [r["name"] for r in rows] == [r.name for r in check_sources.READINGS]
    assert all(float(r["highest"]) > 1 > float(r["decides_use"]) for r in rows)
    assert all((r["compares"], r["clause"], r["why"]) == (s.compares, s.clause, s.why) for r, s in zip(rows, check_sources.READINGS))
    wall = rows[2]
    assert float(wall["paired"]) < 1 and wall["paired_basis"].startswith("solved in M5 Northridge XY") and "calculated at the saved forces" in wall["paired_basis"]   # one solved run, the others say so
    lines = size_report.reading_rows(rows)
    assert len(lines) == 5 and all(len(line) == len(size_report.READING_HEADS) for line in lines)


def test_the_settings_of_every_run_stand_in_one_table():
    """The user on 2 January 2027: "proper transfer these setting to new queue and codex". [REF docs/validation/20270102_PAIR_BARS/README.md]"""
    from components.nonlinear_time_history import peak_window

    rows = list(csv.DictReader((HERE / "Tables/Queue.csv").open(encoding="utf-8")))
    assert len(rows) == 133 == len({(r["layout"], r["event"], r["direction"], r["part"]) for r in rows})
    for r in rows:
        start, length = peak_window.pieces(r["event"], r["direction"])[int(r["part"]) - 1]
        assert (float(r["start_s"]), float(r["length_s"])) == (start, length) and float(r["scale"]) == 1
    # Records change places between XY and YX, and every layout of one interval has the same ones.
    motions = {}
    for r in rows:
        motions.setdefault((r["event"], r["direction"]), set()).add((r["record_X"], r["record_Y"]))
    assert all(len(v) == 1 for v in motions.values())
    assert all(next(iter(motions[e, "XY"])) == next(iter(motions[e, "YX"]))[::-1] for e, _ in motions)
    from components.nonlinear_time_history import bar_pack
    ordinary = {"Kobe", "Landers", "Gorkha", "Loma Prieta", "Kocaeli"}
    for r in rows:
        switch = (r["event"], r["direction"], r["part"]) == ("Hector Mine", "XY", "2") and r["layout"] in ("M4", "M5", "M6")
        assert (r["bars"] == "paired") == bool(r["order"] and (r["event"] in ordinary or switch))
        assert (r["setup_sha256"] == bar_pack.HECTOR_SETUP) == (r["bars"] == "paired")
    assert sum(r["bars"] == "paired" for r in rows) == 73


def test_only_the_bars_differ_between_the_present_and_the_new_runs():
    rows = list(csv.DictReader((HERE / "Tables/Settings.csv").open(encoding="utf-8")))
    assert {r["layout"] for r in rows} == {f"M{k}" for k in range(7)} and len(rows) > 150
    for r in rows:
        assert (r["latest"] == r["paired"]) == (r["item"] != "Bars"), (r["layout"], r["item"])


def test_a_solved_run_takes_the_place_of_the_calculated_value():
    """It counts for the run that had the highest value, and a run with the former bars is no proof. The table of the estimates stays as it is. [REF docs/validation/20270102_PAIR_BARS/README.md]"""
    import sys

    sys.path.insert(0, str(ROOT / "docs/validation/20261231_FINAL_RUNS"))
    import size_report

    before = rows(HERE / "Tables/Readings.csv")
    row = dict(layout="M5", event="Northridge", direction="XY", bars="paired", wall_345="0.96238", wall_place="pier C@0", beam_cover="0.7", beam="303")
    assert size_report.solved(before, []) == before and size_report.solved(before, [dict(row, bars="latest")]) == before
    after = size_report.solved(before, [row])
    assert after[2]["paired"] == "0.96238" and after[2]["paired_basis"] == "solved in M5 Northridge XY, pier C: 0.962. Other runs 0.943, " + before[2]["paired_basis"]
    assert after[4] == before[4]                                                 # the highest cover strain is in M1, which this run does not solve
    cover = size_report.solved(before, [dict(row, layout="M1")])
    assert cover[4]["paired"] == before[4]["paired"] and cover[4]["paired_basis"].startswith("solved in M1 Northridge XY, beam 303: 0.700. Other runs 0.935, ") and cover[2] == before[2]
    assert size_report.solved(before, [dict(row, wall_345="0.5")])[2]["paired"] == before[2]["paired"]       # never below the value of the other runs
