"""Read-only composite pier audit. Forces use the signed lower-node convention of PierForces.

[REF docs/source/components/nonlinear_time_history/composite_shear.py.md]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from components.nbc105.annex_a_rc_detailing import rc_wall_shear_design
from components.nonlinear_time_history import aci_wall_shear, member_histories, wall_steel_plates


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _pair(cut, key, samples=None):
    pair = np.asarray(cut.get(key), dtype=float)
    _require(pair.shape == (2,) and np.isfinite(pair).all() and pair[0] <= pair[1], f"Invalid {key} envelope.")
    if samples is not None:
        # Compare in the precision of the signed float32 samples, not of the JSON extrema.
        _require(float(np.float32(pair[0])) <= samples.min() and samples.max() <= float(np.float32(pair[1])),
                 f"{cut['pier']}@{cut['z_m']} sampled {key} outside accepted-step bounds.")
    return tuple(map(float, pair))


def split_cut(cut, times, total, plate, record_start_s):
    """Concurrent forces at largest sampled absolute total. A nonzero unknown link keeps the residual unallocated.

    [REF docs/source/components/nonlinear_time_history/composite_shear.py.md]
    """
    t, v, p = [np.asarray(x, dtype=float) for x in (times, total, plate)]
    _require(t.ndim == 1 and len(t) > 0 and t.shape == v.shape == p.shape and np.isfinite([t, v, p]).all()
             and np.all(np.diff(t) > 0), "Invalid or unsynchronised history.")
    when, z = float(cut["peak_shear_time_s"]), float(cut["z_m"])
    _require(math.isfinite(when) and when >= 0 and math.isfinite(z) and math.isfinite(record_start_s), "Invalid time or cut.")
    peak = max(map(abs, _pair(cut, "shear_kN", v)))
    plate_peak = max(map(abs, _pair(cut, "plate_shear_kN", p)))
    link = _pair(cut, "link_shear_kN") if cut.get("link_shear_kN") is not None else None
    known = link is not None and link[0] == link[1]
    k = int(np.argmax(abs(v)))
    force, steel = float(v[k]), float(p[k])
    residual = v - p
    j = int(np.argmax(abs(residual)))
    at_peak = bool(np.float32(when) == np.float32(t[k]) and np.float32(peak) == np.float32(abs(force)))
    return dict(pier=cut["pier"], z_m=z, record_s=round(record_start_s + float(t[k]), 6),
                total_kN=force, plate_kN=steel, residual_kN=force - steel,
                rc_kN=force - steel - link[0] if known else None, link_kN=link[0] if known else None,
                plate_fraction=steel / force if force else None, status="RC_RESOLVED" if known else "RC_PLUS_LINK",
                all_step_total_abs_kN=peak, all_step_record_s=round(record_start_s + when, 9), at_all_step_peak=at_peak,
                all_step_plate_abs_kN=plate_peak, sampled_max_abs_residual_kN=float(abs(residual[j])),
                residual_peak_record_s=round(record_start_s + float(t[j]), 6),
                sampled_max_abs_rc_kN=float(np.max(abs(residual - link[0]))) if known else None)


def sampled_cuts(folder, record_start_s, duration_s, states):
    """One row per cut. Reads existing local snapshots only, without restoring or modifying a run.

    [REF docs/source/components/nonlinear_time_history/composite_shear.py.md]
    """
    from components.nonlinear_time_history.wall_coupling_checks import SECTIONS

    folder = Path(folder)
    sections = json.loads((folder / SECTIONS).read_bytes())
    index = json.loads((folder / member_histories.INDEX).read_bytes())
    _require(index["data"] == member_histories.DATA and index["first_column"] == "time_s"
             and index["number"].startswith("float32, little endian") and index["units"] == "kN, m, rad, s",
             "Unexpected member recorder layout or units.")
    data = folder / member_histories.DATA
    _require(sections["samples"] == states and math.isclose(sections["through_s"], duration_s, abs_tol=1e-7),
             "Pier envelope does not cover every accepted state.")
    _require(index["columns"] > 1 and data.stat().st_size % (4 * index["columns"]) == 0, "Partial history row.")
    groups = [g for g in index["groups"] if g["category"] == "PIER"]
    _require(len(groups) == 1, "Expected one pier group.")
    group = groups[0]
    channels, names = group["channels"], group["members"]
    count = len(channels) - len(member_histories.PIER)
    _require(count in (1, 3, 6) and channels == [*member_histories.PIER, *member_histories.PLATE[:count]],
             "Missing or ambiguous signed total and plate channels.")
    cuts = {(c["pier"], c["z_m"]): c for c in sections["cuts"]}
    keys = [(n.rsplit("@", 1)[0], float(n.rsplit("@", 1)[1])) for n in names]
    _require(len(cuts) == len(sections["cuts"]) == len(names) > 0 and set(keys) == set(cuts),
             "Missing, duplicate or mismatched pier/elevation.")
    offset = 1
    for g in index["groups"]:
        _require(g["first"] == offset - 1, "Noncontiguous member recorder group.")
        offset += len(g["members"]) * len(g["channels"])
    _require(index["columns"] == offset, "History width mismatch.")
    # Direct mapping keeps the audit local even if an archive placeholder exists.
    a = np.memmap(data, dtype="<f4", mode="r").reshape(-1, offset)
    t = np.asarray(a[:, 0], float)
    step = index["step_s"]
    _require(len(t) >= 2 and t[0] == 0. and 0. < step and np.all(np.diff(t) <= step + .00251)
             and -.00001 <= duration_s - t[-1] <= step + .00251, "Incomplete 0.0025 s trial sample coverage.")
    first = 1 + group["first"]
    width = len(names) * len(channels)
    series = a[:, first:first + width].reshape(len(t), len(names), len(channels))
    rows = []
    for i, key in enumerate(keys):
        cut = cuts[key]
        _require(cut["peak_shear_time_s"] <= duration_s + 1e-7, "Peak after run end.")
        row = split_cut(cut, t, series[:, i, 0], series[:, i, channels.index("V_PLATE_kN")], record_start_s)
        rows.append(dict(**row, plate_channels=count, samples=len(t), states=states))
    return rows


def _sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def rc_reference(wall, fy, force):
    """RC peak force in kN on net leaves. An unamplified diagnostic with no credit toward composite resistance.

    [REF NBC 105:2025 Annex A §5.2(1–4), printed pp. 76–77, docs/source/components/nonlinear_time_history/composite_shear.py.md]
    """
    width = wall["thickness_mm"] - wall["plate_mm"]
    length = wall["length_mm"]
    dia, spacing = wall["horizontal_bars"]
    result = dict(net_rc_mm=width, rc_peak_stress_MPa=None, rc_reference_MPa=.62 * math.sqrt(wall["fck_MPa"]),
                  rc_bars_mm2_per_spacing=None, provided_mm2_per_spacing=2 * math.pi * dia**2 / 4,
                  rc_reference_status="LINK_UNRESOLVED")
    if force is None:
        return result
    rc = rc_wall_shear_design(thickness_mm=width, wall_length_mm=length, fck_mpa=wall["fck_MPa"],
                              fy_mpa=fy, vertical_ratio=wall["vertical_steel_mm2"] / (width * length),
                              horizontal_spacing_mm=spacing, factored_shear_kn=force, rectangular=True)
    need = rc["required_horizontal_mm2"]
    status = ("AT_OR_ABOVE_STRESS_REFERENCE" if need is None else
              "ABOVE_BAR_REFERENCE" if need > result["provided_mm2_per_spacing"] else "WITHIN_RC_REFERENCE")
    result.update(rc_peak_stress_MPa=rc["shear_stress_mpa"], rc_bars_mm2_per_spacing=need, rc_reference_status=status)
    return result


def review_window(cases, identity):
    """Verify one completed P36 trial and reproduce the full-demand pier screen alongside measured components.

    [REF docs/source/components/nonlinear_time_history/composite_shear.py.md]
    [REF NBC 105:2025 Annex A §5.2(1–4), printed pp. 76–77, ANSI/AISC 341-22 H6.5b–c]
    """
    from components.nonlinear_time_history.wall_coupling_checks import SECTIONS

    _require(identity["layout"] in {f"M{i}" for i in range(7)} and identity["direction"] in {"XY", "YX"}
             and Path(identity["run"]).name == identity["run"], "Unknown case or window path.")
    case = Path(cases) / identity["layout"]
    run = case / "07_NONLINEAR_TIME_HISTORY" / "DAMPED_OUTRIGGER" / identity["run"]
    d = run / "NONLINEAR_RC" / identity["direction"]
    s = json.loads((d / "Case_Summary.json").read_bytes())
    gate = s["completion_gate"]
    cfg = json.loads((run / "Inputs.json").read_bytes())
    design = json.loads((run / "Reinforcement_Design.json").read_bytes())
    built = json.loads((d / "Designed_Reinforcement_In_Model.json").read_bytes())
    _require(identity["run"].startswith(identity["layout"] + "_") and cfg["layout"] == identity["layout"]
             and identity["earthquake"] == s["pair_id"] == cfg["plan"]["event"]
             and identity["part"] == str(cfg["plan"]["peak_part"])
             and identity["direction"] == s["orientation"] == cfg["plan"]["orientation"] and s["limit_state"] == "ULS"
             and s["status"] == "COMPLETED_TRUNCATED_TRIAL" and gate["accepted_channels_finite"] and gate["time_monotonic"]
             and math.isclose(gate["achieved_time_s"], gate["requested_duration_s"], abs_tol=1e-7)
             and s["diagnostics"]["accepted_test_tolerance"] <= 1e-7 and not s["diagnostics"].get("relaxed_tolerance_steps"),
             "Incomplete window, tolerance or identity mismatch.")
    _require(identity["inputs_sha256"] == _sha(run / "Inputs.json") and
             cfg["config_sha256"] == _sha(case / "OpenSees_Complete_Model_Config_V118.json") and
             identity["model_sha256"] == design["model_sha256"] == cfg["model_sha256"] == s["model_sha256"]
             == _sha(case / "OpenSees_Complete_Model_Data_V118.json")
             and built["design_sha256"] == _sha(run / "Reinforcement_Design.json")
             and design["steel_fy_MPa"] == built["steel_fy_MPa"] == 550
             and set(built["wall_plate_m_by_shell"].values()) == {.036}, "Model, inputs, cage or plate changed.")
    cuts = sampled_cuts(d, s["record_start_s"], gate["achieved_time_s"], gate["accepted_states"])
    walls = {w["pier"]: w for w in design["walls"]}
    checks = [x for x in _read_table(d / aci_wall_shear.FILE) if x["scope"] == "PIER"]
    screens = {x["member"]: x for x in checks}
    _require(len(walls) == len(design["walls"]) == len(checks) == 225 and len(cuts) == 375
             and set(screens) == set(walls) == {r["pier"] for r in cuts}, "Pier coverage mismatch.")
    found, peaks = [], {}
    for row in cuts:
        pier = row["pier"]
        wall, screen = walls[pier], screens[pier]
        _require((wall["thickness_mm"], wall["net_mm"], wall["plate_mm"], wall["fck_MPa"]) == (600, 564, 36, 45)
                 and screen["decides"] == "plate", "Expected a P36 screen.")
        capacity = (wall_steel_plates.STRENGTH_FACTOR * wall_steel_plates.SHEAR_YIELD * wall_steel_plates.FY
                    * wall["length_mm"] * wall["plate_mm"] / 1000)
        _require(math.isclose(capacity, wall["plate_shear_kN"]), "Plate strength basis changed.")
        score = aci_wall_shear.DEMAND_FACTOR * row["all_step_total_abs_kN"] / capacity
        peaks[pier] = max(peaks.get(pier, 0.), score)
        found.append(dict(**{k: identity[k] for k in ("layout", "earthquake", "direction", "part", "run")},
                          storey=int(screen["storey"]), **row, screen_ratio=score, plate_reference_kN=capacity,
                          **rc_reference(wall, design["steel_fy_MPa"], row["sampled_max_abs_rc_kN"])))
    _require(all(math.isclose(peaks[p], float(screens[p]["use"]), rel_tol=1e-8) for p in peaks),
             "All-step pier screen disagrees with saved source.")
    summary = dict(**max(found, key=lambda x: x["screen_ratio"]), cuts=len(cuts),
                   rc_resolved=sum(r["rc_kN"] is not None for r in found),
                   above_screen=sum(score > 1 for score in peaks.values()),
                   model_sha256=identity["model_sha256"], inputs_sha256=identity["inputs_sha256"],
                   section_sha256=_sha(d / SECTIONS), index_sha256=_sha(d / member_histories.INDEX))
    return summary, found


def export(cases, manifest, destination):
    """Write separate tables, one governing row per window and one synchronous sample per cut.

    [REF docs/source/components/nonlinear_time_history/composite_shear.py.md]
    """
    destination = Path(destination)
    for name in ("Windows.csv", "Cuts.csv"):
        path = (destination / name).resolve()
        _require(not path.is_relative_to(Path(cases).resolve()) and path != Path(manifest).resolve(),
                 "Keep export files separate from the cases and source register.")
    inventory = _read_table(manifest)
    _require(len(set(r["run"] for r in inventory)) == len(inventory) > 0 and
             len({tuple(r[k] for k in ("layout", "earthquake", "direction", "part")) for r in inventory}) == len(inventory),
             "Missing or duplicate window.")
    summaries, cuts = [], []
    for row in inventory:
        try:
            summary, rows = review_window(cases, row)
        except (ValueError, KeyError, OSError) as exc:
            raise ValueError(f"{row['run']}: {exc}") from exc
        summaries.append(summary)
        cuts.extend(rows)
    destination.mkdir(parents=True, exist_ok=True)
    for name, data in (("Cuts.csv", cuts), ("Windows.csv", summaries)):
        with (destination / name).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("cases", "manifest", "destination"):
        parser.add_argument(argument, type=Path)
    export(**vars(parser.parse_args()))
