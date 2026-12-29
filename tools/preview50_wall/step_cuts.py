"""Opt-in Trial F and matched research model signed pier stream and offline verifier. No solver imports.

Prototype for the instant after PierForces.sample(t, shared=shared). Supply the
same fresh force cache, before another capture or retry. The cache is owned by
the caller. The readback clock and section envelopes must come independently
from the finished run. Pin receipt_sha256 in a separate attempt record.

[REF tools/preview50_wall/README.md]
[REF docs/source/components/nonlinear_time_history/wall_coupling_checks.py.md]
"""

from pathlib import Path
import hashlib
import json
import math
import re

import numpy as np

from .coverage import BOUNDS, CHANNELS

_COUNT = 375
_FIELDS = (
    *CHANNELS,
    *(f"RC_{k}" for k in CHANNELS[:6]),
    *(f"LINK_{k}" for k in CHANNELS[:6]),
)
_SIZE = 8 * (1 + len(_FIELDS) * _COUNT)
_LIMITS = {**BOUNDS, 12: "rc_shear_kN", 18: "link_shear_kN", 19: "link_vertical_kN"}


def _require(ok, why):
    if not ok:
        raise ValueError(why)


def _schema(job):
    """Keep the original Trial F file identity and reject unrelated runs."""
    family = job.get("study", "TrialF")
    _require(family in ("TrialF", "U55R39", "C36R40", "L5R40"), "Unknown pier study")
    prefix = "F" if family == "TrialF" else family
    _require(job["id"].startswith(prefix + "_" + job["layout"] + "_"), "Wrong study prefix")
    if family != "TrialF":
        _require(
            job["layout"] in {f"M{i}" for i in range(7)}
            and job.get("plate_schedule_mm") == {
                "U55R39": [55] * 25,
                "C36R40": [36] * 25,
                "L5R40": [55] * 5 + [36] * 20,
            }[family]
            and all(
                re.fullmatch("[0-9a-f]{64}", job.get(k, ""))
                for k in ("frame_sha256", "motion_x_sha256", "motion_y_sha256")
            ),
            "Incomplete matched model identity",
        )
    return family + "-pier-v1"


def _identity(job, inputs):
    _schema(job)
    plan = job["plan"]
    for digest in (job["model_sha256"], job["config_sha256"], inputs):
        _require(re.fullmatch("[0-9a-f]{64}", digest), "Bad digest")
    matched = job.get("study", "TrialF") != "TrialF"
    axis = plan["orientation"]
    if matched:
        event = plan["event"]
        part = plan.get("peak_part", 1)
        two = {("Kobe", "XY"), ("Hector Mine", "XY"), ("Hector Mine", "YX")}
        _require(
            job["motion_x_sha256"] != job["motion_y_sha256"]
            and event in {"Gorkha", "Kocaeli", "Kobe", "Landers", "Chi-Chi",
                          "Northridge", "Hector Mine", "Loma Prieta"}
            and type(part) is int and (part == 1 or (part == 2 and (event, axis) in two))
            and plan.get("peak_window", True) is True
            and job["id"] == (f"{job['study']}_{job['layout']}_{event.replace(' ', '-')}"
                              f"_{axis}_ULS_{part}"),
            "Mismatched event, horizontal components or direction",
        )
    _require(
        axis in (("XY", "YX") if matched else ("XY",))
        and plan["limit_state"] == "ULS"
        and math.isfinite(plan["duration_s"])
        and plan["duration_s"] > 0
        and math.isfinite(plan["start_s"])
        and plan["start_s"] >= 0,
        "Expected an isolated ULS window with an allowed orientation",
    )
    encoded = json.dumps(
        job, allow_nan=False, sort_keys=True, separators=(",", ":")
    ).encode("utf8")
    return dict(
        job=job["id"],
        job_sha256=hashlib.sha256(encoded).hexdigest(),
        model_sha256=job["model_sha256"],
        config_sha256=job["config_sha256"],
        inputs_sha256=inputs,
        event=plan["event"],
        start_s=plan["start_s"],
        duration_s=plan["duration_s"],
    )


def _keys(cuts):
    keys = [[c["pier"], float(c["z_m"])] for c in cuts]
    _require(
        len(keys) == len(set(map(tuple, keys))) == _COUNT
        and len({p for p, z in keys}) == 225
        and all(p and math.isfinite(z) for p, z in keys),
        "Unexpected cut inventory",
    )
    return keys


def _check_actions(block):
    _require(
        block.shape == (_COUNT, 24) and np.isfinite(block).all(),
        "Invalid signed actions",
    )
    _require(
        np.allclose(
            block[:, :6],
            block[:, 6:12] + block[:, 12:18] + block[:, 18:24],
            rtol=1.0e-10,
            atol=1.0e-6,
        ),
        "Total differs from RC, link and plate sum",
    )


def _parts(p, shared):
    # Project each independent native nodal contribution in the same local
    # convention as PierForces.forces. Never fill a missing response with zero.
    table = np.zeros((len(p.tags), 24))
    for i, tag in enumerate(p.tags):
        _require(tag in shared, "Missing cut element")
        v = np.asarray(shared[tag], dtype=float)
        _require(
            v.ndim == 1 and len(v) >= 6 and np.isfinite(v).all(), "Invalid force vector"
        )
        table[i, : min(len(v), 24)] = v[:24]
    lengths = np.fromiter((len(shared[tag]) for tag in p.tags), dtype=int)
    _require(np.all(p.start + 6 <= lengths[p.rows]), "Missing force at cut station")
    fx, fy, fz, mx, my, mz = (table[p.rows, p.start + i] for i in range(6))
    x = p.axis[p.cut] == 0
    side = np.where(x, fy, fx)
    forces = (
        np.where(x, fx, fy),
        fz,
        p.arm * fz + np.where(x, -my, mx),
        side,
        np.where(x, mx, my),
        mz + np.where(x, 1.0, -1.0) * p.arm * side,
    )
    # Part 0 is RC, 1 is a jamb link and 2 is the embedded plate.
    group = p.part * _COUNT + p.cut
    totals = np.column_stack(
        [np.bincount(group, v, minlength=3 * _COUNT) for v in forces]
    )
    rc, links, plate = np.split(totals, 3)
    native = np.asarray(p.latest)
    _require(
        native.shape == (_COUNT, 12)
        and np.asarray(p.rc_now).shape == (_COUNT,)
        and np.allclose(plate, native[:, 6:], rtol=1.0e-10, atol=1.0e-6)
        and np.allclose(rc[:, 0], p.rc_now, rtol=1.0e-10, atol=1.0e-6),
        "Independent component mismatch",
    )
    result = np.column_stack([native, rc, links])
    _check_actions(result)
    return result


class Recorder:
    """Stream elapsed seconds and 24 actions per cut (kN and kN m).

    Supply a fresh directory, bound job, run Inputs.json digest and the already
    built pier recorder. No completion receipt is emitted on interruption.
    [REF tools/preview50_wall/README.md]
    """

    def __init__(self, folder, job, inputs_sha256, piers):
        self.identity = _identity(job, inputs_sha256)
        self.schema = _schema(job)
        self.folder = Path(folder)
        self.p = piers
        self.keys = _keys(piers.cuts)
        p = piers
        _require(
            len(set(p.tags)) == len(p.tags)
            and np.isin(p.axis, [0, 1]).all()
            and len(p.axis) == _COUNT
            and np.isin(p.part, [0, 1, 2]).all()
            and all(
                c["axis"] == k and c["pier"].startswith("XY"[k])
                for c, k in zip(p.cuts, p.axis)
            )
            and len(p.rows) == len(p.start) == len(p.arm) == len(p.part) == len(p.cut)
            and len(p.rows) == len(set(zip(p.rows, p.start, p.cut)))
            and np.all((p.rows >= 0) & (p.rows < len(p.tags)))
            and np.isin(p.start, [0, 6, 12, 18]).all()
            and np.all((p.cut >= 0) & (p.cut < _COUNT))
            and all(len(set(p.cut[p.part == i])) == _COUNT for i in (0, 2)),
            "Invalid pier topology",
        )
        self.states = 0
        self.time = None
        self.digest = hashlib.sha256()
        self.receipt_sha256 = None

    def __enter__(self):
        self.folder.mkdir()
        self.output = (self.folder / "Actions.f64").open("xb")
        return self

    def capture(self, time_s, shared):
        """Record exactly one accepted state. [REF tools/preview50_wall/README.md]"""
        _require(
            self.p.samples == self.states + 1
            and self.p.time_s == time_s
            and math.isfinite(time_s)
            and (time_s == 0 if self.time is None else time_s > self.time),
            "Missing or stale accepted state",
        )
        block = _parts(self.p, shared)
        row = (
            np.concatenate(([time_s], block.ravel()))
            .astype("<f8", copy=False)
            .tobytes()
        )
        _require(self.output.write(row) == _SIZE, "Incomplete write")
        self.digest.update(row)
        self.states += 1
        self.time = time_s

    def __exit__(self, error, *_):
        self.output.close()
        if error is not None:
            return
        _require(
            self.states > 1
            and self.p.samples == self.states
            and _keys(self.p.cuts) == self.keys
            and math.isclose(self.identity["duration_s"], self.time, abs_tol=1.0e-8),
            "Unfinished capture",
        )
        data = dict(
            schema=self.schema,
            identity=self.identity,
            states=self.states,
            cuts=self.keys,
            channels=_FIELDS,
            data_sha256=self.digest.hexdigest(),
        )
        payload = json.dumps(
            data, allow_nan=False, sort_keys=True, separators=(",", ":")
        ).encode("utf8")
        with (self.folder / "Receipt.json").open("xb") as f:
            f.write(payload)
        self.receipt_sha256 = hashlib.sha256(payload).hexdigest()


def verify(
    folder, job, inputs_sha256, clock, sections, receipt_sha256, *, selected_step=None
):
    """Check an independently pinned stream, accepted times and signed peaks.

    A selected zero-based state is returned only once the full stream passes.
    This checks observations, not structural capacity or native ETABS identity.
    [REF tools/preview50_wall/README.md]
    """
    payload = (Path(folder) / "Receipt.json").read_bytes()
    _require(
        hashlib.sha256(payload).hexdigest() == receipt_sha256, "Receipt digest mismatch"
    )
    info = json.loads(payload)
    identity = _identity(job, inputs_sha256)
    cuts = sections["cuts"]
    path = Path(folder) / "Actions.f64"
    _require(
        info["schema"] == _schema(job)
        and tuple(info["channels"]) == _FIELDS
        and info["identity"] == identity
        and info["cuts"] == _keys(cuts),
        "Wrong case or cuts",
    )
    _require(
        info["states"] == len(clock) == sections["samples"] > 1
        and clock[0] == 0
        and clock[-1] == sections["through_s"]
        and math.isclose(clock[-1], identity["duration_s"], abs_tol=1.0e-8)
        and all(math.isfinite(b) and b > a for a, b in zip(clock, clock[1:]))
        and path.stat().st_size == _SIZE * len(clock),
        "Truncated or inconsistent clock",
    )
    _require(
        selected_step is None
        or type(selected_step) is int
        and 0 <= selected_step < len(clock),
        "Invalid step",
    )
    digest = hashlib.sha256()
    hi = np.full((_COUNT, 24), -np.inf)
    lo = -hi
    peaks = np.zeros((_COUNT, 4))
    times = np.full(_COUNT, -1.0)
    selected = {}
    with path.open("rb") as src:
        for step, t in enumerate(clock):
            row = src.read(_SIZE)
            digest.update(row)
            values = np.frombuffer(row, dtype="<f8")
            _require(
                values.size == 1 + 24 * _COUNT and values[0] == t,
                "Different accepted time",
            )
            block = values[1:].reshape(_COUNT, 24)
            _check_actions(block)
            changed = (times < 0) | (abs(block[:, 0]) > abs(peaks[:, 0]))
            times[changed] = t
            peaks[changed] = block[changed, ::6]
            np.maximum(hi, block, out=hi)
            np.minimum(lo, block, out=lo)
            if step == selected_step:
                selected = dict(
                    step=step,
                    record_s=t + identity["start_s"],
                    channels=_FIELDS,
                    cuts=info["cuts"],
                    values=block.tolist(),
                )
        _require(
            not src.read(1) and digest.hexdigest() == info["data_sha256"],
            "Stream digest mismatch",
        )
    for i, cut in enumerate(cuts):
        _require(times[i] == cut["peak_shear_time_s"], "Wrong peak time")
        for j, key in _LIMITS.items():
            _require(
                np.allclose([lo[i, j], hi[i, j]], cut[key], rtol=1.0e-10, atol=1.0e-6),
                "Incorrect extrema",
            )
        split = cut["at_peak_shear_kN"]
        _require(
            np.allclose(
                peaks[i],
                [split[k] for k in ("total", "plate", "rc", "link")],
                rtol=1.0e-10,
                atol=1.0e-6,
            ),
            "Wrong peak shear components",
        )
    return dict(
        states=len(clock),
        peak_matches=len(cuts),
        data_sha256=digest.hexdigest(),
        **selected,
    )
