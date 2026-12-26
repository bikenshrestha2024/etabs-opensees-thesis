"""NET60 exterior beam flexure with coordinated steel. [REF docs/validation/CHS457_SPLIT.md]"""

from dataclasses import dataclass
from hashlib import sha256
from math import isclose
from pathlib import Path

import numpy as np

from components.nbc105 import chs457_frame as frame
from components.nbc105 import chs457_hooks as hooks
from components.nbc105 import rc_section_design as rc
from components.nbc105.p28_linear import NAMES, rd, require, rows, save

_RECEIPT = {
    "Hooks/Ends": "4e7afe12b09ad40477eaf4fe6dd68cdf286dbd2225578baee7b2a672f43eb5a0",
    "Frame/Schedule": "b91e9dab8ee1c01b03a7382df21f62426fc91667599800e7526f069043b2fd08",
    "Frame/Summary": "ad0779f13af9946dd499d47d26bfc0610841d464bb443b28f638a1c92249cd89",
    "Forces/Layouts": "d9cf377c6dbfb968beb7f459fcdb08c9519e72fe97d13842025ba1743632f8ac",
}


def _check(study, name):
    p = study / (name + ".csv")
    require(
        sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == _RECEIPT[name],
        "NET60 receipt " + name,
    )
    return rows(p)


@dataclass(frozen=True)
class _Split:
    """Outer to inner row populations. [REF docs/validation/CHS457_SPLIT.md]"""

    bars: tuple
    db: float
    offset: float

    def positions(self, edge):
        """Use the original layer pitch with the actual steel in each row. [REF docs/validation/CHS457_SPLIT.md]"""
        pitch = self.db + max(self.db, 25.0)
        return [
            (edge + self.offset + self.db / 2 + i * pitch, n * rc.bar_area(self.db))
            for i, n in enumerate(self.bars)
        ]

    def depth_loss(self, prior):
        """Centroid distance inward, mm. [REF docs/validation/CHS457_SPLIT.md]"""

        def depth(f):
            return sum(y * a for y, a in f.positions(frame.EDGE)) / prior.area

        return depth(self) - depth(prior)


def _face(f, counts, shift):
    count = tuple(map(int, counts.split("/")))
    require(
        len(count) >= f.layers
        and min(count) > 0
        and sum(count) == f.count
        and shift >= 0,
        "split counts or shift",
    )
    return _Split(count, f.diameter, shift)


def _evaluate(pair, values):
    # Keep station and sign together. [REF IS 456:2000 §§38.1,39.1,41.4.2]
    axial, hog, torque = values.T
    extra = rc.torsion_moment(torque, 480, 1000)
    output = []
    for sign, (ten, comp) in zip((1, -1), (pair, pair[::-1]), strict=True):
        curve = rc.beam_curve(480.0, 1000.0, ten, comp, frame.EDGE, 45.0, rd.FY)
        output.append(
            rc.use(
                np.maximum(extra + sign * hog, 0.0), rc.moment_capacity(curve, -axial)
            )
        )
    return np.stack(output, axis=1)


def _key(r):
    return r["beam"], r["zone"]


def _one(r, zone, values, indices, labels):
    original = tuple(hooks._face(r[k]) for k in frame.FACES)
    shifts = list(map(float, r["split_shift_top_bottom_mm"].split("/")))
    loss = list(map(float, r["split_centroid_loss_mm"].split("/")))
    split = []
    for face, kind, shift, delta in zip(
        original, frame.FACES, shifts, loss, strict=True
    ):
        require(zone[kind] == frame._face(hooks._shape(face)), "schedule mismatch")
        trial = _face(face, r["split_" + kind + "_bars"], shift)
        require(
            isclose(trial.depth_loss(face), delta, abs_tol=0.005001),
            "bar centroid mismatch",
        )
        split.append(trial)
    n = len(labels)
    before = _evaluate(original, values)
    after = _evaluate(tuple(split), values)
    require(
        np.isfinite(before).all() and np.isfinite(after).all(),
        "capacity outside curves",
    )
    peak = np.argmax(after)
    i, face = np.unravel_index(peak, after.shape)
    lay, method, case = labels[indices[i]]
    row = {
        k: r[k]
        for k in (
            "beam",
            "zone",
            "node",
            "axis",
            "level",
            "split_clear_mm",
            "split_centroid_loss_mm",
        )
    }
    row.update(
        layout=lay,
        action=method,
        case=case,
        face=frame.FACES[face],
        compression_kN=-values[i, 0],
        hogging_kNm=values[i, 1],
        torque_kNm=values[i, 2],
        equivalent_kNm=rc.torsion_moment(values[i, 2], 480, 1000),
        before_same=before[i, face],
        baseline_peak=before.max(),
        trial_peak=after.max(),
        release="OPEN",
    )
    return row, [
        frame.ff.combos._largest(u.max(axis=1), indices, n) for u in (before, after)
    ]


def build(study, out):
    """Recheck 550 NET60 exterior end schedules under the 266 captured actions.
    [REF docs/validation/CHS457_SPLIT.md]
    """
    study, out = Path(study), Path(out)
    data = _check(study, "Hooks/Ends")
    zones = {_key(r): r for r in _check(study, "Frame/Schedule")}
    maxima = {
        (r["layout"], r["action"]): float(r["trial_peak"])
        for r in _check(study, "Frame/Summary")
    }
    _check(study, "Forces/Layouts")
    require(
        len({_key(r) for r in data}) == len(data) == 550
        and len(zones) == 1786
        and len(maxima) == 42,
        "coverage",
    )
    source = study.with_name("Common480_SHS350x16_R84x15_P28")
    p, d, a, place, labels = frame._load(
        source, study, case_folder=study.with_name("CHS457")
    )
    spans = frame._layout(p, d["beams"])
    sections = {_key(r): r for r in d["beams"]}
    ends = []
    all_cases = []
    for r in data:
        ref = sections[_key(r)]
        require(
            (ref["width_mm"], ref["depth_mm"], ref["fck_MPa"], rd.FY)
            == (480.0, 1000.0, 45.0, 500.0),
            "RC frame grade or size",
        )
        values, indices = rd.zone_actions(p, a, place, spans[r["beam"]], r["zone"])
        end, record = _one(r, zones[_key(r)], values, indices, labels)
        ends.append(end)
        all_cases.append(record)
    before, after = np.stack(all_cases, axis=1)
    require(before.shape == after.shape == (550, 266), "case count")
    summaries = []
    for name in NAMES:
        for key in frame.ACTIONS:
            ix = [i for i, r in enumerate(labels) if r[:2] == (name, key)]
            old = before[:, ix].max(axis=1)
            new = after[:, ix].max(axis=1)
            require(
                old.max() <= maxima[name, key] + 1e-9,
                "baseline flexure exceeds published total",
            )
            k = new.argmax()
            summaries.append(
                {
                    "layout": name,
                    "action": key,
                    "checked": len(new),
                    "baseline_over": int((old > 1).sum()),
                    "baseline_peak": old.max(),
                    "trial_over": int((new > 1).sum()),
                    "trial_peak": new.max(),
                    "beam": ends[k]["beam"],
                    "zone": ends[k]["zone"],
                    "case": labels[ix[after[k, ix].argmax()]][2],
                }
            )
    for key in frame.ACTIONS:
        ix = [i for i, r in enumerate(labels) if r[1] == key]
        for end, peak in zip(ends, after[:, ix].max(axis=1), strict=True):
            end[key] = peak
    save(out / "Ends.csv", ends)
    save(out / "Summary.csv", summaries)
    return summaries
