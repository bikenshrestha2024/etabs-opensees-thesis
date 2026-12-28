"""One trial beam schedule across P28 baseline and brace/connector sensitivities.

[REF docs/source/components/nbc105/p28_joint_bars.py.md]
"""

from pathlib import Path

import numpy as np

from components.nbc105 import common_design, p28_forces, p28_joint
from components.nbc105 import rc_section_design as rc
from components.nbc105.p28_linear import (
    BASE,
    FRAME_SOLVER_TAG_BASE,
    NAMES,
    STATES,
    cc,
    rd,
    require,
    save,
    schedule,
)

REVIEW = "Sensitivity only. Recheck joints, column hierarchy, anchorage, detailing, FRAME25 and histories."


class BeamActions(rd.Actions):
    """Retain only the beam arrays needed by design_beams, one force block at a time. [REF docs/source/components/nbc105/p28_joint_bars.py.md]"""

    def __init__(self, size, members):
        self.names, self.signed, self.adjacent = [], [], {}
        self.frame_g, self.frame_e = (
            np.empty((size * 25, members, 2, 6)) for _ in range(2)
        )
        self.gravity = []

    def gravity_shear(self, at):
        return [v[at] for v in self.gravity]

    def bending_sets(self, index, components, *, at=None, factor=None):
        """Vectorized equivalent of Actions.sets at a beam face, with independent MRSM signs."""
        require(
            at is not None
            and factor is None
            and components == [0, 4, 3]
            and not self.adjacent,
            "unexpected beam action",
        )
        if not hasattr(self, "_cases"):
            signs = np.unique(rd.SIGNS3, axis=0)
            mask = ~np.array(self.signed)[:, None] | (np.abs(signs.sum(1)) == 3)
            self._cases, ids = np.nonzero(mask)
            self._signs = signs[ids]

        def cut(block):
            f = block[:, index]
            return (f[:, 0] * (1 - at) + f[:, 1] * at)[:, components][self._cases]

        return cut(self.frame_g) + self._signs * cut(self.frame_e), self._cases


def _cage(row):
    return tuple(
        row[k] for k in ("beam", "zone", "segments", "top", "bottom", "side", "hoops")
    )


def _load(batch, baseline, jobs):
    first = None
    sources = []
    for name in NAMES:
        case, design, meta = schedule(batch.parents[2], name)
        payload = case.payload
        sources.append(
            {
                "layout": name,
                "model": meta["model"],
                "config": meta["config"],
                "design": meta["design"],
                "baseline": Path(baseline).name,
            }
        )
        if first is None:
            first, saved = payload, design["beams"]
            pieces = common_design._pieces(first)
            spans = rd.beam_zones(first)
            members = sorted(i for i, r in pieces.items() if r[0] == "BEAM")
            require(len(members) == 3300 and len(spans) == 750, "beam inventory")
        require(
            common_design._pieces(payload) == pieces
            and rd.beam_zones(payload) == spans
            and all(
                _cage(a) == _cage(b)
                for a, b in zip(saved, design["beams"], strict=True)
            ),
            f"{name} different frame or bars",
        )
    actions = BeamActions(len(jobs), len(members))
    labels = []
    pairs, signed = [], []
    for j, (trial, name) in enumerate(jobs):
        a = p28_forces.locate(batch, name, trial, baseline)
        where = {
            int(row["tag"]) - FRAME_SOLVER_TAG_BASE: i
            for i, row in enumerate(a.frames)
            if row["category"] == "BEAM"
        }
        require(
            sorted(where) == members
            and all(a.frames[where[i]]["object"] == pieces[i][1] for i in members),
            f"beam tags {trial} {name}",
        )
        require(
            len(a.names) == len(set(a.names)) == 25
            and a.names[0] == "ULS_GRAVITY"
            and not a.adjacent
            and all(
                sum(p.startswith(method + "_" + s + "_") for p in a.names)
                == (8 if s == "ULS" else 4)
                for method in ("ESM", "MRSM")
                for s in STATES
            )
            and (not j or a.names == pairs and a.signed == signed),
            "mixed case lists or Annex B",
        )
        pairs, signed = a.names, a.signed
        order = [where[i] for i in members]
        part = slice(25 * j, 25 * (j + 1))
        actions.frame_g[part] = a.frame_g[:, order]
        actions.frame_e[part] = a.frame_e[:, order]
        actions.gravity.append(a.shear_gravity[order])
        require(
            all(
                np.isfinite(x).all()
                for x in (
                    actions.frame_g[part],
                    actions.frame_e[part],
                    actions.gravity[-1],
                )
            ),
            "nonfinite beam action",
        )
        actions.signed.extend(signed)
        actions.names.extend(f"{trial} {name} {pair}" for pair in pairs)
        labels.extend((trial, name, pair) for pair in pairs)
        del a
    return first, saved, actions, {i: k for k, i in enumerate(members)}, labels, sources


def _areas(row):
    return tuple(rc.Face(*row[k]).area for k in ("top", "bottom"))


def _sways(payload, rows):
    """Plastic-end shear contribution in the same clear span used by design_beams."""
    index = {(r["beam"], r["zone"]): r for r in rows}
    result = {}
    for span in rd.beam_zones(payload):
        beam = span["beam"]
        a, b = index[beam, "START"], index[beam, "END"]
        clear = (
            span["end_m"]
            - span["start_m"]
            - sum(v or 0.0 for v in span["half_width_m"])
        )
        result[beam] = (
            rc.OVERSTRENGTH
            * max(
                a["Mr_hogging_kNm"] + b["Mr_sagging_kNm"],
                b["Mr_hogging_kNm"] + a["Mr_sagging_kNm"],
            )
            / clear
        )
    return result


def _hoops(row, cap, demand, saved=None):
    """Full shear and torque envelope on one cage. Retain the original hoop layout as a floor.

    [REF IS 456:2000 §§26.5.1.6, 40, 41.4.3 and NBC 105:2025 Annex A §4.1.3]
    """
    shear = max(cap, demand["V_analysis_kN"])
    torque = demand["T_kNm"]
    width, depth = row["width_mm"], row["depth_mm"]
    edge = rd.COVER["BEAM"] + rd.HOOP_ALLOWANCE
    top, bottom = [rc.Face(*row[k]) for k in ("top", "bottom")]
    tension = min(top, bottom, key=lambda f: f.area)
    h = rc.select_beam_hoops(
        shear,
        torque,
        width=width,
        depth=depth,
        edge=edge,
        tension=tension,
        fck=row["fck_MPa"],
        fy=rd.FY,
        hinge=row["zone"] != "MIDDLE",
        smallest_bar=min(top.diameter, bottom.diameter),
        tie_centre=rd.COVER["BEAM"] + 6,
    )
    # Compare to the actual saved ties, or strengthen by increasing bar size, leg count or frequency.
    chosen = (
        row["hoops"]
        if saved is None
        else {
            "hoop_mm": max(saved["hoop_mm"], h["hoop_mm"]),
            "spacing_mm": min(saved["spacing_mm"], h["spacing_mm"]),
            "legs": max(saved["legs"], h["legs"]),
        }
    )
    outer = 0.0
    if h["stress_MPa"] > h["concrete_MPa"]:
        inset = 2 * edge + tension.diameter
        outer = (
            torque
            * 1e6
            / (
                (width - inset)
                * (depth - inset)
                * rc.STEEL_FACTOR
                * min(rd.FY, rc.STIRRUP_FY_LIMIT)
            )
        )
    per_leg = rc.bar_area(chosen["hoop_mm"]) / chosen["spacing_mm"]
    provided = chosen["legs"] * per_leg * 1000
    ratio = max(
        h["stress_MPa"] / h["stress_limit_MPa"],
        h["needed_mm2_per_m"] / provided,
        outer / (2 * per_leg),
    )
    return dict(
        h,
        **{k: chosen[k] for k in ("hoop_mm", "spacing_mm", "legs")},
        provided_mm2_per_m=provided,
        use=ratio,
    )


def _adjust(payload, saved, proposed):
    old, new = _sways(payload, saved), _sways(payload, proposed)
    for a, b in zip(saved, proposed, strict=True):
        require(
            a["segments"] == b["segments"]
            and a["side"] == b["side"]
            and all(v >= u - 1e-8 for u, v in zip(_areas(a), _areas(b))),
            "incompatible beam scheme",
        )
        # The common gravity term stays fixed. Replace only the sway term to evaluate the saved cage.
        cap = b["V_capacity_kN"]
        b["saved_cap_kN"] = cap - new[b["beam"]] + old[b["beam"]]
        b["saved_hoop_use"] = _hoops(a, b["saved_cap_kN"], b)["use"]
        b["hoops"] = _hoops(b, cap, b, a["hoops"])
        b["use"] = max(b["bending_use"], b["hoops"]["use"])


def _envelope(payload, rows, actions, place):
    values = np.array(list(cc._beams(payload, rows, actions, place)))
    require(
        values.shape == (1750, len(actions.names)) and np.isfinite(values).all(),
        "incomplete beam check",
    )
    return values


def _report(saved, proposed, labels, before, after):
    pairs = []
    for i, (trial, name, pair) in enumerate(labels):
        r = {
            "trial": trial,
            "layout": name,
            "pair": pair,
            "method": pair.split("_")[0] if pair != "ULS_GRAVITY" else "Gravity",
            "state": "SLS" if "_SLS_" in pair else "ULS",
        }
        for key, values in (("saved", before), ("trial", after)):
            idx = int(values[:, i].argmax())
            r.update(
                {
                    key + "_over": int((values[:, i] > 1).sum()),
                    key + "_peak": float(values[idx, i]),
                    key + "_beam": saved[idx]["beam"],
                    key + "_zone": saved[idx]["zone"],
                }
            )
        pairs.append(r)
    beams = []
    for i, (a, b) in enumerate(zip(saved, proposed, strict=True)):
        r = {
            "beam": a["beam"],
            "zone": a["zone"],
            "z_m": a["z_m"],
            "side": a["side"],
            "tags": " ".join(str(t + FRAME_SOLVER_TAG_BASE) for t in a["segments"]),
            "saved_top": a["top"],
            "saved_bottom": a["bottom"],
            "trial_top": b["top"],
            "trial_bottom": b["bottom"],
            "faces_changed": a["top"] != b["top"] or a["bottom"] != b["bottom"],
            "saved_capacity_kN": b["saved_cap_kN"],
            "trial_capacity_kN": b["V_capacity_kN"],
            "shear_kN": b["V_analysis_kN"],
            "torque_kNm": b["T_kNm"],
            "saved_hoop_use": b["saved_hoop_use"],
            "trial_hoop_use": b["hoops"]["use"],
            "trial_stress_MPa": b["hoops"]["stress_MPa"],
            "limit_MPa": b["hoops"]["stress_limit_MPa"],
            "trial_reason": b["reason"],
        }
        for key, row, v in (("saved", a, before), ("trial", b, after)):
            r.update(
                {
                    key + "_" + k: row["hoops"][k]
                    for k in ("hoop_mm", "spacing_mm", "legs", "provided_mm2_per_m")
                }
            )
            r[key + "_pair_peak"] = float(v[i].max())
            r[key + "_pair"] = " ".join(labels[int(v[i].argmax())])
        r["hoops_changed"] = any(
            r["saved_" + k] != r["trial_" + k]
            for k in ("hoop_mm", "spacing_mm", "legs")
        )
        beams.append(r)
    summary = {
        "layout_trials": len(labels) // 25,
        "case_rows": len(pairs),
        "zones": len(beams),
        "changed_faces_zones": sum(r["faces_changed"] for r in beams),
        "changed_hoop_zones": sum(r["hoops_changed"] for r in beams),
        "changed_beams": len(
            {r["beam"] for r in beams if r["faces_changed"] or r["hoops_changed"]}
        ),
        "saved_over_zones": int((before.max(1) > 1).sum()),
        "trial_over_zones": int((after.max(1) > 1).sum()),
        "saved_pair_peak": float(before.max()),
        "trial_pair_peak": float(after.max()),
        "saved_hoop_flags": sum(r["saved_hoop_use"] > 1 for r in beams),
        "trial_hoop_flags": sum(r["trial_hoop_use"] > 1 for r in beams),
        "saved_hoop_peak": max(r["saved_hoop_use"] for r in beams),
        "trial_hoop_peak": max(r["trial_hoop_use"] for r in beams),
        "other_flags": sum(bool(r["trial_reason"]) for r in beams),
        "review": REVIEW,
    }
    return summary, pairs, beams


def build(batch, out, baseline="verified"):
    """Recheck saved and proposed bars on all 625 paired case rows without changing a model. [REF docs/source/components/nbc105/p28_joint_bars.py.md]"""
    batch, out = Path(batch).resolve(), Path(out).resolve()
    jobs = [(BASE, n) for n in NAMES] + list(p28_joint.cases())
    require(len(jobs) == len(set(jobs)) == 25, "incomplete set of joint studies")
    for trial, name in jobs:
        if trial != BASE:
            require(
                all(
                    (batch / "interaction" / f"{trial}_{name}_{s}.done").is_file()
                    for s in STATES
                ),
                f"Incomplete {trial} {name}",
            )
    payload, saved, actions, place, labels, sources = _load(batch, baseline, jobs)
    minimum = {(r["beam"], r["zone"]): _areas(r) for r in saved}
    require(len(minimum) == 1750, "duplicate beam zone")
    proposed = rd.design_beams(payload, actions, place, minimum_faces=minimum)
    before = _envelope(payload, saved, actions, place)
    _adjust(payload, saved, proposed)
    after = _envelope(payload, proposed, actions, place)
    summary, pairs, beams = _report(saved, proposed, labels, before, after)
    save(out / "Sources.csv", sources)
    save(out / "Beams.csv", beams)
    save(out / "Pairs.csv", pairs)
    save(out / "Summary.csv", [summary])
    return summary
