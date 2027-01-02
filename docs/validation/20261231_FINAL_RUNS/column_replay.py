"""Replay finished Trial 3 column axial comparisons from saved traces, without a solver.

Called by saved_evidence.build on published, completed intervals.
The sampled peak uses the frame recorder. The finer peak uses every accepted
state. The separate 0.40 fck Ag comparison is a design reference. The project's
0.80 P0 cap uses plain cylinder strength and steel. The saved confined law is
identified independently. No biaxial or restraint approval follows.
[REF docs/validation/20261231_FINAL_RUNS/column_runs.py]
[REF docs/validation/20261230_CONFINED_STRENGTH/confined_columns.py]
[REF components/nonlinear_time_history/record_demands.py]
"""
from __future__ import annotations

from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import re

import numpy as np


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _read(path, digest=None):
    raw = path.read_bytes()
    if digest is not None:
        _check(hashlib.sha256(raw).hexdigest() == digest, f"Digest mismatch for {path.name}")
    return json.loads(raw)


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _columns(design, materials, full, group):
    assigned = {c["member"]: c for c in design["frame_map"] if c["kind"] == "COLUMN"}
    saved = {s["section_tag"]: s for s in materials["layouts"] if s["kind"] == "COLUMN"}
    _check(materials["frame_cores_confined"]["COLUMN"] and materials["steel_fy_MPa"] == design["steel_fy_MPa"] == 550,
           "Unexpected column material basis")
    _check(len(assigned) == len(group["members"]) == 450 and set(assigned) == set(group["members"]), "Column identity mismatch")
    info = []
    for member, tag in zip(group["members"], group["tags"], strict=True):
        row = assigned[member]
        frame, = row["indices"]
        _check(frame + full["frame_tag_base"] == tag, "Column tag mismatch")
        sec = design["sections"][row["matched_id"]]
        core = saved[materials["frame_section"][str(frame)]]
        _check(core["core_confined"] and core["core_law"][0] == "Concrete04" and core["cover_law"][0] == "Concrete01"
               and core["fck_MPa"] == float(sec["fck_MPa"]) == 45 and core["fco_MPa"] == 36
               and -core["cover_law"][1] == 1000 * core["fco_MPa"]
               and math.isclose(-core["core_law"][1], 1000 * core["fcc_MPa"])
               and 0 < core["eps_cc"] < core["eps_cu"]
               and float(sec["width_mm"]) == float(sec["depth_mm"]) == core["width_mm"] == core["depth_mm"] == 1300,
               f"Unexpected concrete law or section for column {member}")
        areas = [a for _, _, a in json.loads(sec["fibres_y_z_mm_area_mm2"])]
        diameters = Counter(round(math.sqrt(4 * a / math.pi)) for a in areas)
        steel, gross = sum(areas), core["width_mm"] * core["depth_mm"]
        _check(len(areas) == core["bars"] and set(diameters) <= {36, 40} and math.isclose(steel, float(sec["As_mm2"]), abs_tol=.001),
               f"Reinforcement mismatch for column {member}")
        cap = .8 * (.85 * core["fco_MPa"] * (gross - steel) + design["steel_fy_MPa"] * steel) / 1000
        info.append(dict(column=member, storey=1 + full["storey_of"][str(tag)],
                         bars=" + ".join(f"{n}Ø{d}" for d, n in sorted(diameters.items())),
                         As_mm2=round(steel, 5), fcc_MPa=round(core["fcc_MPa"], 8),
                         cap_kN=cap, reference_kN=.40 * core["fck_MPa"] * gross / 1000))
    return info


def _forces(data, idx, group, info, full, gate):
    _check(idx["data"] == "Member_History.f32" and idx["first_column"] == "time_s" and
           "Frame N is positive in tension" in idx["sign"], "Unsupported sign or member history")
    raw = np.memmap(data / "Member_History.f32", mode="r", dtype="<f4").reshape(-1, idx["columns"])
    stride = len(group["channels"])
    start = 1 + group["first"] + group["channels"].index("N")
    sample = -np.array(raw[:, start:start + len(info) * stride:stride], dtype=float)
    ts = np.array(raw[:, 0], dtype=float)
    with (data / "Column_Axial_History.csv").open(encoding="utf-8-sig", newline="") as f:
        header = next(csv.reader(f))
        keys = ["time_s", *(f"C{c['column']}_S{c['storey']}_N_kN" for c in info)]
        _check(len(header) == len(keys) and set(header) == set(keys), "Missing or duplicate axial recorder")
        table = np.loadtxt(f, delimiter=",", usecols=[header.index(key) for key in keys])
    tf, fine = table[:, 0], table[:, 1:]
    _check(len(tf) == gate["accepted_states"] == full["samples"] and full["status"] == "COMPLETE"
           and np.isfinite(table).all() and np.isfinite(sample).all() and np.isfinite(ts).all()
           and tf[0] == ts[0] == 0 and np.all(np.diff(ts) > 0) and np.all(np.diff(tf) > 0)
           and math.isclose(tf[-1], gate["achieved_time_s"], abs_tol=1e-6)
           and math.isclose(tf[-1], ts[-1], abs_tol=1e-6), "Incomplete sampled or fine column traces")
    at = np.minimum(np.searchsorted(tf, ts), len(tf) - 1)
    at -= np.abs(tf[at - 1] - ts) < np.abs(tf[at] - ts)
    _check(np.all(np.diff(at) > 0) and np.allclose(tf[at], ts, rtol=0., atol=1e-6)
           and np.allclose(fine[at], sample, rtol=8e-8, atol=1e-5), "Sampled and fine recorder mismatch")
    recorder, = (r for r in full["native"] if r["file"] == "Column_Peak_Local_Force.out")
    _check(recorder["source"] == group["members"] and recorder["tags"] == group["tags"], "Column envelope identity mismatch")
    values = np.loadtxt(data / recorder["file"]).reshape(3, len(info), len(recorder["channels"]))
    envelope = -values[0, :, recorder["channels"].index("N_J")]
    _check(np.allclose(envelope, fine.max(axis=0), rtol=6e-7, atol=1e-5), "Column native peaks differ from fine histories")
    return ts, sample, tf, fine


def _one(base, record, published, prior=None):
    name = record["run"]
    _check(re.fullmatch(r"OutriggerBeamsT3_M[0-6]_[A-Za-z0-9-]+_(?:XY|YX)_ULS_[1-9][0-9]*", name), "Unrecognized run name")
    top, = (base / s / "Runs" / name for s in ("Critical", "Nonlinear_M0_M6") if (base / s / "Runs" / name / "Finished.json").is_file())
    done = _read(top / "Finished.json")
    ident = _read(top / "Identity.json", done["identity_sha256"])
    job, config = ident["job"], ident["config"]
    plan = job["plan"]
    _check(done["run"] == name.removeprefix("OutriggerBeamsT3_") and job["id"] == name
           and plan["orientation"] in ("XY", "YX") and job["layout"] == record["layout"]
           and plan["event"] == record["event"] and plan["orientation"] == record["direction"]
           and str(plan["peak_part"]) == record["part"] and plan["column_core"] == "CONFINED"
           and math.isclose(plan["start_s"], float(record["start_s"]), abs_tol=1e-7)
           and math.isclose(plan["duration_s"], float(record["length_s"]), abs_tol=1e-7),
           "Run, motion, interval or core identity differs")
    case = top / done["run"]
    if prior is not None:
        _check(job["model_sha256"] == prior["model_sha256"] and
               config["expected_reinforcement_sha256"] == prior["design_sha256"] and
               prior["n_fine"] == str(done["gate"]["accepted_states"]), "Prior column identity differs")
        return prior
    data = case / "NONLINEAR_RC" / plan["orientation"]
    end = _read(case / "Completed.json", done["completed_sha256"])
    design = _read(case / "Reinforcement_Design.json", config["expected_reinforcement_sha256"])
    materials = _read(data / "Designed_Reinforcement_In_Model.json")
    _check(end["model_sha256"] == design["model_sha256"] == job["model_sha256"]
           and end["column_core"] == "CONFINED" and design["table_digest_sha256"] == job["design_table_sha256"]
           and materials["design_sha256"] == config["expected_reinforcement_sha256"], "Model or bars differ")
    idx = _read(data / "Member_History_Index.json")
    full = _read(data / "Full_Recorder_Index.json")
    group, = (g for g in idx["groups"] if g["category"] == "COLUMN")
    info = _columns(design, materials, full, group)
    ts, sample, tf, fine = _forces(data, idx, group, info, full, done["gate"])
    caps = np.array([c["cap_kN"] for c in info])
    references = np.array([c["reference_kN"] for c in info])
    i, j = np.unravel_index((sample / caps).argmax(), sample.shape)
    k, m = np.unravel_index((fine / caps).argmax(), fine.shape)
    h, b = np.unravel_index((fine / references).argmax(), fine.shape)
    _check(info[j]["column"] == published["place"] and info[j]["storey"] == int(published["storey"])
           and abs(sample[i, j] / caps[j] - float(published["use"])) < .00000501, "Published sampled peak differs")
    def peak(label, column, time_s, force):
        item = info[column]
        fields = dict(item, cap_kN=round(caps[column], 7), local_s=round(float(time_s), 6),
                      record_s=round(plan["start_s"] + float(time_s), 6), force_kN=round(float(force), 8),
                      axial_use=round(float(force / caps[column]), 10), reference_use=round(float(force / references[column]), 10))
        return {label + "_" + key: value for key, value in fields.items()}
    return dict(run=name, layout=record["layout"], event=record["event"], direction=record["direction"],
                part=record["part"], bars=record["bars"], model_sha256=job["model_sha256"],
                design_sha256=config["expected_reinforcement_sha256"], fck_MPa=45, fco_MPa=36, fy_MPa=550,
                cover="Concrete01", core="Concrete04", n_columns=len(info), n_sample=len(ts), n_fine=len(tf),
                published_axial_use=published["use"], **peak("sample", j, ts[i], sample[i, j]),
                **peak("fine", m, tf[k], fine[k, m]), **peak("reference", b, tf[h], fine[h, b]))


def replay(outputs, sizes, *, verified=None):
    """Return a row per published case. [REF docs/validation/20261231_FINAL_RUNS/column_runs.py]"""
    base = Path(outputs) / "OutriggerBeams" / "T3"
    records = _rows(Path(sizes) / "Response.csv")
    checks = [r for r in _rows(Path(sizes) / "Checks.csv") if r["check"] == "axial_use"]
    held = {r["run"]: r for r in checks}
    _check(len(records) == len(checks) == len(held) and set(held) == {r["run"] for r in records} and bool(held),
           "Ambiguous run identities")
    previous = verified or {}
    _check(previous.keys() <= held.keys(), "Unmatched previous columns")
    return [_one(base, record, held[record["run"]], previous.get(record["run"])) for record in records]
