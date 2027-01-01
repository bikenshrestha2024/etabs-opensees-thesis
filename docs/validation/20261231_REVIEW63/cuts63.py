"""[REF docs/source/docs/validation/20261231_REVIEW63/cuts63.py.md]
Review 63. Run python -u -B -X utf8 cuts63.py M1 <new output folder> from the repo root.

Only the two receipt-bound Trial 3 Gorkha XY windows are admitted. Reuse the
Review 58 signed cut and coupling audit. Add a paired all-state and sampled
interaction table from the same pass. Every reported action is simultaneous.
1.1 Fy is an expected-strength sensitivity. It does not revise model strength.
"""

import argparse
import csv
import ctypes
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil

import psutil

psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS if os.name == "nt" else 19)
for var in (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[var] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
import numpy as np

AUDIT = Path("docs/validation/20261231_REVIEW58/cuts58.py")
PIN = "45b786d57cbffa5d6c884615d22ab7d6c3ee545d037495c360b78d3698f3c27c"
RECEIPTS = {
    "M1": (
        "Gorkha",
        3124,
        "ed173e5539f6d6e3404b074a6087f768bb0bebb75a963a106ade56f1f89b4914",
    ),
    "M3": (
        "Gorkha",
        3122,
        "4c16ab0e4a8dd7e12e7a90d00b04c02cdf67745569be779ed6dc2f5a3ae23d5f",
    ),
}


def gates(target):
    """[REF docs/source/docs/validation/20261231_REVIEW63/cuts63.py.md] Windows disk, available RAM and free commit in GiB before reading the signed stream."""

    class Perf(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong),
            *[
                (k, ctypes.c_size_t)
                for k in (
                    "total",
                    "limit",
                    "peak",
                    "phys",
                    "avail",
                    "cache",
                    "kernel",
                    "paged",
                    "nonpaged",
                    "page",
                )
            ],
            ("counts", ctypes.c_ulong * 3),
        ]

    info = Perf()
    info.cb = ctypes.sizeof(info)
    if not ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(info), info.cb):
        raise ctypes.WinError()
    disk = min(shutil.disk_usage(p).free for p in (Path.cwd(), target.resolve().anchor))
    supply = (
        np.array([disk, info.avail * info.page, (info.limit - info.total) * info.page])
        / 2**30
    )
    if np.any(supply < [25, 5, 7]):
        raise RuntimeError(f"Low disk, available RAM or free commit in GiB {supply}")
    print("Disk, available RAM, free commit GiB", supply)


def supplement(audit, layout, reports):
    """[REF docs/source/docs/validation/20261231_REVIEW63/cuts63.py.md] Observe the verified positions and cut histories in a private runpy module only."""
    from components.nonlinear_time_history import aci_wall_shear, wall_steel_plates

    data, indices = [], []
    original_header, original_cut = audit["header_rows"], audit["member"]
    native = audit["rows"](reports / "Member_Checks.csv")

    def headers(folder, design, identity, idx, clock, sampled, positions):
        indices.append(positions)
        return original_header(folder, design, identity, idx, clock, sampled, positions)

    def member(cut, wall, floor, clock, start, history):
        result, peaks, error = original_cut(cut, wall, floor, clock, start, history)
        (index,) = indices
        limit = aci_wall_shear.limit(
            45, 550, wall["horizontal_ratio"], single=True
        ).expected
        capacity = limit * result["rc_area_mm2"] / 1000
        for basis in ("all_f64", "sampled_f32"):
            # binding() has proved bitwise agreement with the native float32
            # sampled total and plate, including their signs and exact state indices.
            full = basis == "all_f64"
            selected = history if full else history[index]
            total, steel = selected[:, :2].transpose(1, 0, 2)
            if not full:
                total, steel = (v.astype("<f4").astype(float) for v in (total, steel))
            v, n, m = steel[:, :3].T
            rem = total[:, 0] - v
            criteria = {}
            for fy in (0.9, 1.1):
                _, use = wall_steel_plates.elastic_use(
                    wall, n, m, abs(v), expected=fy > 1
                )
                if full and fy == 0.9:
                    audit["check"](use.max(), result["NMV_reference"])
                criteria[f"NMV_{fy:.1f}Fy"] = use
            criteria["RC_plus_link"] = abs(rem) / capacity
            if full:
                criteria["RC_only"] = abs(selected[:, 2, 0]) / capacity
            for check, series in criteria.items():
                assert np.isfinite(series).all()
                k = int(series.argmax())
                step = k if full else int(index[k])
                data.append(
                    dict(
                        layout=layout,
                        basis=basis,
                        criterion=check,
                        storey=floor,
                        cut=result["cut"],
                        pier=result["pier"],
                        z_m=result["z_m"],
                        plate_mm=result["plate_mm"],
                        states=len(series),
                        use=series[k],
                        above_one=int(np.sum(series > 1)),
                        step=step,
                        time_s=clock[step],
                        record_s=start + clock[step],
                        plate_V_kN=v[k],
                        plate_N_kN=n[k],
                        plate_M_kNm=m[k],
                        total_V_kN=total[k, 0],
                        remainder_kN=rem[k],
                        signed_RC_f64_kN=selected[k, 2, 0],
                        signed_link_f64_kN=selected[k, 3, 0],
                        expected_RC_MPa=limit,
                        net_RC_mm2=result["rc_area_mm2"],
                    )
                )
        return result, peaks, error

    def export(path):
        assert (
            len(data)
            == len({(r["basis"], r["criterion"], r["cut"]) for r in data})
            == 375 * 7
        )
        for key, needle in (
            ("NMV_1.1Fy", "Axial force, bending and shear of the plate"),
            ("RC_plus_link", "Residual shear in RC and jamb links"),
        ):
            best = max(
                (
                    r
                    for r in data
                    if r["criterion"] == key and r["basis"] == "sampled_f32"
                ),
                key=lambda r: r["use"],
            )
            (published,) = [r for r in native if needle in r["check"]]
            assert best["pier"] == published["member"] and best["storey"] == int(
                published["storey"]
            )
            np.testing.assert_allclose(
                best["use"],
                float(published["demand"]) / float(published["limit"]),
                rtol=1e-5,
            )
        with (path / "Yield.csv").open("x", encoding="utf-8", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=data[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)

    audit["main"].__globals__.update(header_rows=headers, member=member)
    return export


def main(layout, destination):
    """[REF docs/source/docs/validation/20261231_REVIEW63/cuts63.py.md]"""
    gates(destination)
    assert hashlib.sha256(AUDIT.read_text("utf8").encode()).hexdigest() == PIN
    if not __debug__:
        raise RuntimeError("Assertion checks are required")
    event, states, digest = RECEIPTS[layout]
    job = f"OutriggerBeamsT3_{layout}_{event}_XY_ULS_1"
    calculation = runpy.run_path(str(AUDIT))
    base = calculation["BASE"]
    target = base / "Runs" / job
    reports = base / "Reports" / job
    marker = (target / "Finished.json").read_bytes()
    assert hashlib.sha256(marker).hexdigest() == digest
    receipt = json.loads(marker)
    assert receipt["gate"]["accepted_states"] == states == receipt["cuts"]["states"]
    assert (
        receipt["gate"]["achieved_time_s"]
        == receipt["gate"]["requested_duration_s"]
        == 7.5
    )
    assert receipt["gate"]["max_accepted_step_s"] <= 0.002500001
    report = json.loads((reports / "Run_Report.json").read_bytes())
    assert (
        report["layout"] == layout and report["status"] == "COMPLETED_TRUNCATED_TRIAL"
    )
    assert report["run"].startswith(f"{event} XY, ULS,")
    for name in ("Run_Report.xlsx", "Run_Report.docx", "Member_Checks.csv"):
        assert (reports / name).stat().st_size > 0
    assert not destination.exists()
    export = supplement(calculation, layout, reports)
    calculation["main"](job, destination)
    export(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", choices=tuple(RECEIPTS))
    parser.add_argument("destination", type=Path)
    arguments = parser.parse_args()
    main(arguments.layout, arguments.destination)
