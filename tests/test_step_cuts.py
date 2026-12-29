"""Synthetic pier-force cache. No solver, recorded ground motion or queue.

[REF tools/preview50_wall/README.md]
"""

from types import SimpleNamespace

import numpy as np
import pytest
from tools.preview50_wall import step_cuts as sc

JOB = dict(
    id="F_M5_Gorkha_XY_ULS_1",
    layout="M5",
    plan=dict(
        event="Gorkha",
        orientation="XY",
        start_s=41.785,
        duration_s=0.0025,
        limit_state="ULS",
    ),
    model_sha256="d" * 64,
    config_sha256="a" * 64,
)
INPUTS = "1" * 64
CLOCK = [0.0, 0.000625, 0.0025]


def _fixture():
    n = 375
    ids = np.arange(n)
    cuts = [
        dict(
            pier=f"{'XY'[i%2]}{i%224}" if i != 374 else "X224",
            z_m=float(i // 224),
            axis=i % 2,
        )
        for i in range(n)
    ]
    return SimpleNamespace(
        cuts=cuts,
        axis=ids % 2,
        tags=list(range(n * 3)),
        rows=np.arange(n * 3),
        start=np.zeros(n * 3, dtype=int),
        arm=np.ones(n * 3),
        part=np.tile([0, 1, 2], n),
        cut=np.repeat(ids, 3),
    )


def _state(p, i):
    p.samples = i + 1
    p.time_s = CLOCK[i]
    # Fx, Fy, Fz, Mx, My, Mz. Nonzero link forces must be added independently.
    a = [1.0, -3.0, 2.0][i]
    vector = np.array([2.0, 3.0, 4.0, 5.0, 7.0, 11.0]) * a
    shared = {k: vector * [4, -1, 2][k % 3] for k in p.tags}
    term = np.array([[2, 4, -3, 3, 5, 14], [3, 4, 9, 2, 7, 9]], dtype=float)[p.axis] * a
    p.latest = np.column_stack([term * 5, term * 2])
    p.rc_now = term[:, 0] * 4
    return shared


def _record(folder, job=JOB):
    p = _fixture()
    history = []
    with sc.Recorder(folder, job, INPUTS, p) as w:
        for i, t in enumerate(CLOCK):
            w.capture(t, _state(p, i))
            history.append(p.latest.copy())
    cuts = []
    for i, key in enumerate(p.cuts):
        series = np.asarray(history)[:, i, :]
        total = series[1, 0]
        cut = {
            **key,
            "peak_shear_time_s": CLOCK[1],
            "at_peak_shear_kN": dict(
                total=total, rc=4 * total / 5, link=-total / 5, plate=2 * total / 5
            ),
        }
        for j, name in sc.BOUNDS.items():
            cut[name] = [np.min(series[:, j]), np.max(series[:, j])]
        for name, j, scale in [
            ("rc_shear_kN", 0, 4 / 5),
            ("link_shear_kN", 0, -1 / 5),
            ("link_vertical_kN", 1, -1 / 5),
        ]:
            y = series[:, j] * scale
            cut[name] = [min(y), max(y)]
        cuts.append(cut)
    return dict(
        folder=folder,
        job=job,
        inputs_sha256=INPUTS,
        clock=CLOCK,
        sections=dict(cuts=cuts, samples=3, through_s=CLOCK[-1]),
        receipt_sha256=w.receipt_sha256,
    )


def test_verify_signed_cutback(tmp_path):
    """Both axes and independent link actions. [REF tools/preview50_wall/README.md]"""
    args = _record(tmp_path / "one")
    r = sc.verify(**args, selected_step=1)
    assert r["states"] == 3 and r["peak_matches"] == 375
    assert r["record_s"] == pytest.approx(41.785 + 0.000625)
    assert r["values"][0][::6] == [-30, -12, -24, 6]
    assert r["values"][1][::6] == [-45, -18, -36, 9]
    with pytest.raises(FileExistsError):
        _record(tmp_path / "one")


@pytest.mark.parametrize(
    "kind",
    [
        "missing",
        "short",
        "duplicate",
        "nonfinite",
        "total",
        "rc",
        "plate",
        "cut",
        "clock",
    ],
)
def test_reject_record(tmp_path, kind):
    """Fail closed on invalid native observations. [REF tools/preview50_wall/README.md]"""
    p = _fixture()
    shared = _state(p, 0)
    if kind == "missing":
        shared.pop(1)
    if kind == "short":
        shared[1] = [0] * 5
    if kind == "duplicate":
        p.rows[0] = 1
    if kind == "nonfinite":
        shared[1][0] = float("nan")
    if kind == "total":
        p.latest[0, 0] += 1
    if kind == "rc":
        p.rc_now[0] += 1
    if kind == "plate":
        p.latest[0, 10] += 1
    if kind == "cut":
        p.cuts[1] = p.cuts[0]
    if kind == "clock":
        p.samples = 2
    with pytest.raises(ValueError):
        with sc.Recorder(tmp_path / "a", JOB, INPUTS, p) as w:
            w.capture(0.0, shared)
    assert not (tmp_path / "a" / "Receipt.json").exists()


@pytest.mark.parametrize(
    "kind",
    [
        "time",
        "peak",
        "signed",
        "input",
        "job",
        "identity",
        "truncated",
        "tamper",
        "envelope",
        "link",
        "scale",
    ],
)
def test_reject_readback(tmp_path, kind):
    """Corruption and cross-run reuse. [REF tools/preview50_wall/README.md]"""
    a = _record(tmp_path / "a")
    cut = a["sections"]["cuts"][0]
    if kind == "time":
        a["clock"] = [0.0, 0.001, 0.0025]
    if kind == "peak":
        cut["peak_shear_time_s"] = 0.0
    if kind == "signed":
        cut["at_peak_shear_kN"]["rc"] *= 2
    if kind == "input":
        a["inputs_sha256"] = "c" * 64
    if kind == "job":
        a["job"] = {**JOB, "config_sha256": "8" * 64}
    if kind == "identity":
        a["receipt_sha256"] = "0" * 64
    if kind == "envelope":
        cut["vertical_kN"][0] -= 1
    if kind == "link":
        cut["link_shear_kN"][0] -= 1
    if kind == "scale":
        a["job"] = {**JOB, "plan": {**JOB["plan"], "scale": 2.0}}
    if kind in ("tamper", "truncated"):
        f = a["folder"] / "Actions.f64"
        b = f.read_bytes()
        f.write_bytes(b[:-1] if kind == "truncated" else b[:-1] + bytes([b[-1] ^ 1]))
    with pytest.raises(ValueError):
        sc.verify(**a)


@pytest.mark.parametrize("family,levels", [("U55R39", 25), ("C36R40", 0), ("L5R40", 5)])
def test_matched_plate_history(tmp_path, family, levels):
    """Distinct study identities and all 25 storeys are mandatory."""
    job = dict(
        JOB,
        study=family,
        id=f"{family}_M5_Gorkha_XY_ULS_1",
        frame_sha256="3" * 64,
        motion_x_sha256="4" * 64,
        motion_y_sha256="5" * 64,
        plate_schedule_mm=[55] * levels + [36] * (25 - levels),
    )
    args = _record(tmp_path / family, job)
    assert sc.verify(**args, selected_step=1)["peak_matches"] == 375
    for change in (
        {"plate_schedule_mm": [55, 55] + [36] * 23},
        {"id": JOB["id"]},
        {"study": "P36"},
        {"motion_y_sha256": "1" * 64},
        {"frame_sha256": "old"},
    ):
        with pytest.raises(ValueError):
            sc.verify(**{**args, "job": {**job, **change}})


@pytest.mark.parametrize("family,n", [("L5R40", 5), ("C36R40", 0), ("U55R39", 25)])
def test_kocaeli_swapped_axes_are_bound(tmp_path, family, n):
    """The matched YX stream cannot verify against another XY or record identity."""
    job = dict(JOB, study=family, id=f"{family}_M5_Kocaeli_YX_ULS_1",
               plan=dict(JOB["plan"], event="Kocaeli", orientation="YX", start_s=2.125),
               frame_sha256="c" * 64, motion_x_sha256="e" * 64, motion_y_sha256="f" * 64,
               plate_schedule_mm=[55] * n + [36] * (25 - n))
    args = _record(tmp_path / family, job)
    assert sc.verify(**args, selected_step=1)["peak_matches"] == 375
    for change in (dict(id=job["id"].replace("YX", "XY")),
                   dict(plan=dict(job["plan"], orientation="XY")),
                   dict(plan=dict(job["plan"], orientation="XX")),
                   dict(motion_x_sha256=job["motion_y_sha256"]),
                   dict(plan=dict(job["plan"], event="Gorkha"))):
        with pytest.raises(ValueError):
            sc._identity(dict(job, **change), INPUTS)
    with pytest.raises(ValueError):
        sc._identity(dict(JOB, plan=dict(JOB["plan"], orientation="YX")), INPUTS)


@pytest.mark.parametrize("event,axis,part", [("Gorkha", "YX", 1), ("Kobe", "XY", 2),
                                             ("Hector Mine", "YX", 2), ("Loma Prieta", "XY", 1)])
def test_trial_id_has_exact_event_and_interval(event, axis, part):
    job = dict(JOB, study="L5R40", id=f"L5R40_M5_{event.replace(' ', '-')}_{axis}_ULS_{part}",
               plan=dict(JOB["plan"], event=event, orientation=axis, peak_part=part),
               plate_schedule_mm=[55]*5+[36]*20, motion_x_sha256="d"*64,
               motion_y_sha256="e"*64, frame_sha256="f"*64)
    assert sc._identity(job, INPUTS)["event"] == event
    for override in (dict(peak_part=3), dict(peak_part=0), dict(peak_window=False), dict(event="Landers")):
        with pytest.raises(ValueError):
            sc._identity(dict(job, plan=dict(job["plan"], **override)), INPUTS)
