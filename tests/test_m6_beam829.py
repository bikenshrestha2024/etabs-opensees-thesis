"""Check header 829 receipts using accepted histories only. No native analysis here."""

import csv
import hashlib
import io
import json
import math
import os
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_beam829 as beam

RAMP = "Reversal829_1"
REPEAT = "Reversal829_2"
SMOOTH = "Reversal829_smooth"


def test_summarize_follows_absolute_extrema_but_keeps_final_work_signed():
    rows = [
        [0.4, 0.005, 10, 0.003, 3, 0.012, 10, -10, 2e-10, 4e-10, 1e-11, 9],
        [0.8, -0.005, -20, -0.004, 8, -0.013, -20, 20, 3e-10, 2e-10, -3e-11, 8],
    ]
    result = beam.summarize("newton", 1, False, True, rows, -3)
    assert result["accepted"] == 2
    assert result["code"] == -3
    assert result["iterations"] == 11 and result["max_iter"] == 8
    assert result["shear_kN"] == 20 and result["slip_m"] == 0.004
    assert result["RY_rad"] == 0.013 and result["balance_kN"] == 3e-11
    assert result["work_kJ"] == 8


@pytest.mark.parametrize(("count", "code"), [(0, -3), (3, 0), (4, -3)])
def test_reject_false_completeness(count, code):
    with pytest.raises(ValueError, match="Incomplete"):
        beam.summarize(
            "search", 1, False, False, [[0.0] * len(beam.FIELDS)] * count, code
        )


@pytest.fixture(scope="module")
def receipts():
    if not os.getenv("M6_OPENING_ROOT"):
        pytest.skip("Set M6_OPENING_ROOT to check the saved private receipts")
    root = Path(os.environ["M6_OPENING_ROOT"]) / "Load_Path"
    archive = Path(os.environ.get("M6_BEAM829_ARCHIVE", root))
    if not all(
        (archive / name / "Results.json").is_file() for name in (RAMP, REPEAT, SMOOTH)
    ):
        pytest.skip("Requires the three saved reversal receipts")
    outputs = {}
    for name in (RAMP, REPEAT, SMOOTH):
        folder = archive / name
        meta = json.loads((folder / "Results.json").read_bytes())
        raw = (folder / "History.csv").read_bytes()
        assert hashlib.sha256(raw).hexdigest() == meta["history_sha256"]
        assert meta.get("smooth", False) is (name == SMOOTH)
        assert meta["case"] == "829"
        groups = defaultdict(list)
        for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
            assert row["transient"] in ("True", "False") and row["slab"] in (
                "True",
                "False",
            )
            key = (
                row["method"],
                int(row["steps_per_leg"]),
                row["transient"] == "True",
                row["slab"] == "True",
            )
            groups[key].append({field: float(row[field]) for field in beam.FIELDS})
        outputs[name] = (meta, groups)
    first = outputs[RAMP][0]
    for filename, expected in first["hashes"].items():
        with (root / "SharedPair/XY" / filename).open("rb") as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == expected
    assert all(meta["hashes"] == first["hashes"] for meta, _ in outputs.values())
    return outputs


def test_repeatability_and_grid(receipts):
    first = receipts[RAMP][0]
    assert {**first, "smooth": False} == receipts[REPEAT][0]
    assert first["native"] == "3.8.0"
    assert first["sy_m"] == pytest.approx(9.886772274291874e-6, rel=1e-10)
    for name, (meta, groups) in receipts.items():
        assert len(groups) == len(meta["cases"]) == 42
        assert groups.keys() == {
            (c["method"], c["steps_per_leg"], c["transient"], c["slab"])
            for c in meta["cases"]
        }
        assert sum(map(len, groups.values())) == (15417 if name == SMOOTH else 11021)
        assert set(groups) == {
            (method, n, dynamic, slab)
            for method in ("newton", "search", "initial_current")
            for dynamic in (False, True)
            for slab in (False, True)
            for n in ((40, 80, 160, 320) if dynamic else (10, 40, 100))
        }
        passed = Counter(c["method"] for c in meta["cases"] if c["code"] == 0)
        assert (
            passed == {"initial_current": 14, "search": 12, "newton": 2}
            if name == SMOOTH
            else passed == {"initial_current": 14, "search": 2}
        )
        assert (
            max(
                c["max_iter"] for c in meta["cases"] if c["method"] == "initial_current"
            )
            == 4
        )


@pytest.mark.parametrize("name", (RAMP, SMOOTH))
def test_methods_at_matching_complete_steps(receipts, name):
    groups = receipts[name][1]
    for (method, n, dynamic, slab), rows in groups.items():
        if method == "initial_current" or len(rows) != 4 * n:
            continue
        benchmark = groups["initial_current", n, dynamic, slab]
        for a, b in zip(rows, benchmark, strict=True):
            assert abs(a["time_s"] - b["time_s"]) < 1e-10
            assert abs(a["shear_kN"] - b["shear_kN"]) < 2e-5
            assert abs(a["slip_m"] - b["slip_m"]) < 1e-11
            assert abs(a["work_kJ"] - b["work_kJ"]) < 4e-9


@pytest.mark.parametrize("name", (RAMP, SMOOTH))
def test_static_step_sensitivity(receipts, name):
    groups = receipts[name][1]
    for slab in (True, False):
        coarse = groups["initial_current", 40, False, slab]
        fine = groups["initial_current", 100, False, slab]
        assert abs(fine[-1]["work_kJ"] / coarse[-1]["work_kJ"] - 1) < 0.0009
        for a, b in zip(coarse[1::2], fine[4::5], strict=True):
            assert abs(a["time_s"] - b["time_s"]) < 1e-10
            assert abs(a["shear_kN"] - b["shear_kN"]) < 2e-10


@pytest.mark.parametrize("name", (RAMP, REPEAT, SMOOTH))
def test_accepted_clock_boundary_force_and_work(receipts, name):
    meta, groups = receipts[name]
    controls = (0.0, 0.005, -0.005, 0.005, 0.0)
    for case in meta["cases"]:
        n = case["steps_per_leg"]
        dynamic = case["transient"]
        slab = case["slab"]
        rows = groups[case["method"], n, dynamic, slab]
        assert len(rows) == case["accepted"]
        assert (len(rows) == 4 * n) == (case["code"] == 0)
        assert case["time_s"] == rows[-1]["time_s"]
        assert case["iterations"] == sum(r["iterations"] for r in rows)
        assert case["max_iter"] == max(r["iterations"] for r in rows)
        for key in (
            "shear_kN",
            "slip_m",
            "RY_rad",
            "free_force_kN",
            "free_moment_kNm",
            "balance_kN",
        ):
            assert case[key] == max(abs(r[key]) for r in rows)
        assert (
            max(case["free_force_kN"], case["free_moment_kNm"], case["balance_kN"])
            < 1e-8
        )
        assert case["shear_kN"] <= meta["vn_kN"] + 1e-8
        u0 = v0 = 0.0
        increments = []
        work = 0.0
        for step, r in enumerate(rows, 1):
            assert all(map(math.isfinite, r.values()))
            leg, i = divmod(step - 1, n)
            phase = (i + 1) / n
            fraction = math.sin(math.pi * phase / 2) ** 2 if name == SMOOTH else phase
            imposed = controls[leg] * (1 - fraction) + controls[leg + 1] * fraction
            assert abs(r["time_s"] - step * 0.4 / n) < 1e-10
            assert abs(r["displacement_m"] - imposed) < 1e-10
            if not dynamic:
                support_sum = r["left_Z_kN"] + r["right_Z_kN"]
                assert abs(support_sum) < 1e-8
                assert support_sum == r["balance_kN"]
            if not slab:
                assert r["RY_rad"] == 0
            u1, v1 = r["slip_m"], r["shear_kN"]
            if step in (n, 2 * n, 3 * n):
                assert u1 * imposed > 0 and v1 * imposed > 0
            increments.append((v1 + v0) * (u1 - u0) / 2)
            work += increments[-1]
            assert abs(work - r["work_kJ"]) < 1e-10
            u0, v0 = u1, v1
        assert abs(case["work_kJ"] - math.fsum(increments)) < 1e-10


@pytest.mark.parametrize(
    ("name", "slab", "work_change_percent", "shear_difference"),
    [
        (RAMP, True, 6.37505, 794.77),
        (RAMP, False, 2.01141, 653.18),
        (SMOOTH, True, 0.0314924, 45.451),
        (SMOOTH, False, 0.104523, 113.52),
    ],
)
def test_dynamic_step_sensitivity_at_common_times(
    receipts, name, slab, work_change_percent, shear_difference
):
    groups = receipts[name][1]
    coarse, fine = (groups["initial_current", n, True, slab] for n in (160, 320))
    assert len(coarse) == 640 and len(fine) == 1280
    change = 100 * (fine[-1]["work_kJ"] / coarse[-1]["work_kJ"] - 1)
    delta = []
    for a, b in zip(coarse, fine[1::2], strict=True):
        assert abs(a["time_s"] - b["time_s"]) < 1e-10
        delta.append(abs(a["shear_kN"] - b["shear_kN"]))
    assert change == pytest.approx(work_change_percent, abs=1e-5)
    assert max(delta) == pytest.approx(shear_difference, abs=0.01)


@pytest.mark.parametrize("folder", ["H473_Recovery", "H473_TriangleRecovery"])
def test_second_storey_shared_header_recovery_if_present(folder):
    root = os.environ.get("M6_OPENING_ROOT")
    if not root:
        pytest.skip("No local building")
    parent = Path(root) / "Load_Path"
    target = parent / folder
    if not (target / "Results.json").exists():
        pytest.skip("No saved second-storey trial")
    meta = json.loads((target / "Results.json").read_bytes())
    data = (target / "History.csv").read_bytes()
    assert hashlib.sha256(data).hexdigest() == meta["history_sha256"]
    assert meta["case"] == "473"
    for key, digest in meta["hashes"].items():
        assert (
            hashlib.sha256((parent / "SharedPair/XY" / key).read_bytes()).hexdigest()
            == digest
        )
    rows = list(csv.DictReader(io.StringIO(data.decode("utf8"))))
    assert len(meta["cases"]) == 14
    assert len(rows) == 6000
    assert all(
        r["accepted_method"] in {"newton", "initial_current", "search"} for r in rows
    )
    for trial in meta["cases"]:
        assert trial["accepted"] == trial["steps_per_leg"] * 4 and trial["code"] == 0
        assert trial["free_force_kN"] < 1e-6 and trial["balance_kN"] < 1e-7
    assert all(math.isfinite(float(r["shear_kN"])) for r in rows)
