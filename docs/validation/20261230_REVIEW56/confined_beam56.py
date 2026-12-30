"""Review 56. Frame confinement only, with a closed M2 reference.
[REF docs/source/docs/validation/20261230_REVIEW56/confined_beam56.py.md]
[REF README_confined_beam.md]
"""

import csv
import hashlib
import io
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path

for key in (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[key] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
sys.dont_write_bytecode = True
import psutil

if os.name == "nt":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)
import numpy as np

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root))
from components.nbc105.reinforcement_design import HOOP_ALLOWANCE
from components.nonlinear_time_history import bar_pack
from components.nonlinear_time_history import designed_reinforcement as dr
from components.nonlinear_time_history.material_source_sets import peer_single_source
from components.sections.column_confinement_option import ASSUMPTIONS
from components.sections.concrete_grade import grade_properties

out = root.parent / "outputs"
q = out / "Study56/Review"
common = out / "OutriggerBeams/T1/Nonlinear_M0_M6"
job = "OutriggerBeamsT1_M2_Loma-Prieta_XY_ULS_1"
closed = common / "Runs" / job
run = closed / "M2_Loma-Prieta_XY_ULS_1"
xy = run / "NONLINEAR_RC/XY"
frames = "e14296a79d6fdf5444c224103f9c2612941e7e978d33fcbcc7ab8bee149d12ee"
peaks = "23f430bb392eaaddee9be0f35044a1439b4655dba9ddb02c4bb1f9416809cec6"


def check(value, name):
    if not value:
        raise ValueError(name)


def verified(path, digest):
    raw = path.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == digest, path)
    if path.suffix == ".json":
        return json.loads(raw)
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))


def reference():
    end = verified(
        closed / "Finished.json",
        "2ffb5ab7aa95c56c79e3650a0efa0acb9c7b49819f08c7876a180951bcc0821a",
    )
    completed = verified(run / "Completed.json", end["completed_sha256"])
    check(
        completed["beam_core"] == "CONFINED"
        and completed["coupling_beams"] == "HINGE"
        and completed["status"] == "NONLINEAR_RC_PROCESS_FINISHED",
        job,
    )
    inputs = verified(
        run / "Inputs.json",
        "673b9d52ed7981eb8506283e55fb988655c4d9f410d46b10dde0763e6cb9a018",
    )
    pack = verified(
        common / "Bars/M2/Verified.json",
        "1a9383739c8b884ccc54fc226df4efbb0b8174d571f1e6d06fda9dc7f5a23118",
    )
    report = verified(
        xy / dr.REPORT,
        "39fdefd3e579a1cbb65c00ea4b6753a6391bc479cd1583fa2bb3c14ac8c297ec",
    )
    design = verified(run / "Reinforcement_Design.json", report["design_sha256"])
    check(
        report["design_sha256"] == pack["sha256"]["Reinforcement_Design.json"]
        and design["model_sha256"] == inputs["model_sha256"] == pack["model_sha256"]
        and report["steel_fy_MPa"] == 550,
        job,
    )
    headers = verified(
        common / "Bars/M2/HeaderMap.csv", pack["sha256"]["HeaderMap.csv"]
    )
    measured = verified(
        xy / "Coupling_Beam_Checks.csv",
        "4802632d0587b9ae45c79e7a00f891d7e34a9397ff6fa1023f13dd5277e8afff",
    )
    caps = {x["beam"]: float(x["capacity_kN"]) for x in measured}
    check(
        len(headers)
        == len(caps)
        == len(measured)
        == len({x["object"] for x in headers})
        == 100,
        "headers",
    )
    for x in headers:
        As = int(x["diagonal_count"]) * math.pi * float(x["bar_mm"]) ** 2 / 4
        V = 2 * As * 550 * math.sin(math.radians(float(x["angle_deg"]))) / 1000
        check(
            math.isclose(caps[x["object"]], V)
            and math.isclose(float(x["design_strength_kN"]), 0.87 * V),
            x["object"],
        )

    layouts = {x["section_tag"]: x for x in report["layouts"] if x["kind"] == "BEAM"}
    segments, tags = {}, defaultdict(set)
    for item in design["frame_map"]:
        if item["kind"] != "BEAM":
            continue
        section = bar_pack.frame_row(design["sections"][item["matched_id"]])[
            "model_section"
        ]
        check(section[5] == 25, item["member"])
        core = dr.frame_core(section, 36.0, 0.002, 550.0, 0.6)
        for i in item["indices"]:
            x = layouts[report["frame_section"][str(i)]]
            check(
                i not in segments
                and x["core_confined"]
                and x["fco_MPa"] == 36
                and x["cover_law"] == ["Concrete01", -36000.0, -0.002, 0.0, -0.006]
                and x["core_law"][0] == "Concrete04"
                and x["core_law"][-1] == 36000000.0
                and all(
                    math.isclose(x[k], core[v])
                    for k, v in (
                        ("fcc_MPa", "fcc"),
                        ("eps_cc", "ecc"),
                        ("eps_cu", "ecu"),
                    )
                ),
                i,
            )
            segments[i] = item["member"], x
            tags[item["member"]].add(x["section_tag"])
    check(len(tags) == 750 and len(segments) == 3300 and len(layouts) == 89, "frame")
    index = verified(
        xy / "Full_Recorder_Index.json",
        "de0369fd2c26191649f97140cce7e8c3ad3b51b632d0ac55adcfc274f0888afa",
    )
    native = sorted(
        (
            x
            for x in index["native"]
            if x["file"].startswith(("Beam_Peak_Core", "Beam_Peak_Cover"))
        ),
        key=lambda x: x["file"],
    )
    digest = hashlib.sha256()
    seen, limits = set(), defaultdict(lambda: defaultdict(list))
    for entry in native:
        name = entry["file"]
        raw = (xy / name).read_bytes()
        digest.update(name.encode() + b"\0" + hashlib.sha256(raw).digest())
        kind = name.split("_")[2].lower()
        check(entry["channels"] == [kind + "_stress_kN_m2", kind + "_strain"], name)
        a = np.loadtxt(io.BytesIO(raw)).reshape(3, len(entry["tags"]), 2)
        check(
            np.isfinite(a).all()
            and np.allclose(a[2], np.maximum(-a[0], a[1]), rtol=2e-5),
            name,
        )
        for tag, member, (stress, strain) in zip(
            entry["tags"], entry["source"], a[0], strict=True
        ):
            actual, x = segments[tag - index["frame_tag_base"]]
            key = tag, kind, *name.split("_")[3:5]
            check(
                member == actual
                and key not in seen
                and x[kind + "_material_tag"] == entry["request"][-2],
                key,
            )
            seen.add(key)
            limit = x["eps_cu" if kind == "core" else "eps_cover_lost"]
            limits[member][kind].append(
                (max(0.0, -strain) / limit, -strain, x["section_tag"], -stress / 1000)
            )
    check(
        len(native) == 296 and len(seen) == 52800 and digest.hexdigest() == peaks,
        "envelopes",
    )
    result = {}
    for member, ids in tags.items():
        core = limits[member]["core"]
        cover = limits[member]["cover"]
        use, strain, tag, _ = max(core)
        result[member] = {
            "M2_zones_tags": " ".join(map(str, sorted(ids))),
            "M2_cover_mm": 25,
            "M2_fco_MPa": 36,
            "M2_min_fcc_MPa": min(layouts[i]["fcc_MPa"] for i in ids),
            "M2_max_fcc_MPa": max(layouts[i]["fcc_MPa"] for i in ids),
            "M2_cover_peak_MPa": max(v[3] for v in cover),
            "M2_cover_loss_use": max(cover)[0],
            "M2_core_peak_MPa": max(v[3] for v in core),
            "M2_governing_tag": tag,
            "M2_core_strain": strain,
            "M2_limit": layouts[tag]["eps_cu"],
            "M2_core_limit_use": use,
        }
    return result


def row(x):
    def val(k):
        return int(x[k])

    width, depth, d, count, layers, cover, link = map(
        val,
        (
            "width_mm",
            "depth_mm",
            "bar_mm",
            "bars_per_face",
            "layers",
            "cover_mm",
            "link_mm",
        ),
    )
    face = count, d, layers
    section = dr.beam_section(
        {
            "width_mm": width,
            "depth_mm": depth,
            "fck_MPa": val("fck_MPa"),
            "top": face,
            "bottom": face,
            "side": (val("side_each"), val("side_mm")),
            "hoops": {
                "hoop_mm": link,
                "spacing_mm": val("pitch_mm"),
                "legs": val("legs"),
            },
        },
        cover,
    )
    check(
        section[3] == 45
        and cover == 40
        and val("fy_MPa") == 550
        and val("tie_credit_MPa") == 415
        and HOOP_ALLOWANCE == 16
        and val("side_mm") == 16
        and section[-1] == 6
        and len(section[4]) == count * 2 + 8
        and section[-2] <= count // layers,
        x["beam"],
    )
    grade = grade_properties("M45")
    fco, e0 = grade["fc_cylinder_mpa"], abs(grade["eps_c0"])
    C = dr.frame_core(section, fco, e0, 550.0, 0.6)
    tie = dr.frame_core(section, fco, e0, 415.0, 0.6)
    lower = dr.frame_core((*section[:-3], 16, *section[-2:]), fco, e0, 550.0, 0.6)
    alt = grade_properties("M50")
    upper = dr.frame_core(
        (*section[:3], 50, *section[4:]),
        alt["fc_cylinder_mpa"],
        abs(alt["eps_c0"]),
        550.0,
        0.6,
    )
    fc, ecc, ecu = C["fcc"], C["ecc"], C["ecu"]
    Ec = 2 * fco / e0
    check(
        0 < fc / ecc < Ec and 0 < e0 < ecc < ecu and tie["ecu"] > tie["ecc"], x["beam"]
    )
    exponent = Ec / (Ec - fc / ecc)
    eta = ecu / ecc
    ratio = eta * exponent / (exponent - 1 + eta**exponent)
    check(0 < ratio < 1, x["beam"])
    ecu05 = 0.004 + (ecu - 0.004) * 0.05 / 0.06
    return {
        "storey": val("storey"),
        "beam": x["beam"],
        "receiver": val("receiver"),
        "cage": x["cage"],
        "width_mm": width,
        "depth_mm": depth,
        "bar_mm": d,
        "each_face": count,
        "layers": layers,
        "side_each": val("side_each"),
        "side_mm": val("side_mm"),
        "cover_mm": cover,
        "link_mm": link,
        "legs_y": section[-2],
        "legs_z": section[-1],
        "pitch_mm": section[7],
        "core_width_mm": width - 2 * cover - link,
        "core_depth_mm": depth - 2 * cover - link,
        "generic_minus_detail_edge_mm": HOOP_ALLOWANCE - link,
        "fck_MPa": 45,
        "fco_MPa": fco,
        "eps_co": e0,
        "cover_lost": 0.006,
        "Ec_MPa": Ec,
        "fyh_MPa": 550,
        "fcc_MPa": fc,
        "eps_cc": ecc,
        "eps_cu": ecu,
        "post_peak_gap": ecu - ecc,
        "stress_at_cutoff_MPa": ratio * fc,
        "cutoff_fraction": ratio,
        "min_hoop_strain_for_peak": 0.06 * (ecc - 0.004) / (ecu - 0.004),
        "eps_cu_if_hoop_005": ecu05,
        "early_cutoff_if_005": int(ecu05 <= ecc),
        "fcc_if_tie415_MPa": tie["fcc"],
        "eps_cu_if_tie415": tie["ecu"],
        "fcc_if_uniform_db16_MPa": lower["fcc"],
        "M50_fcc_sensitivity_MPa": upper["fcc"],
    }


def main():
    check(
        ASSUMPTIONS["hoop_ultimate_strain"] == 0.06
        and peer_single_source()["frame_section"]["cover_epsU"] == -0.006,
        "strain assumptions",
    )
    source = verified(q / "FrameBeams56.csv", frames)
    saved = reference()
    check(
        len(source) == 750
        and {x["beam"] for x in source} == set(saved)
        and len({x["cage"] for x in source}) == 35,
        "beam identities",
    )
    entries = [row(x) | saved[x["beam"]] for x in source]
    st = io.StringIO(newline="")
    writer = csv.DictWriter(st, fieldnames=list(entries[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(entries)
    body = st.getvalue().encode()
    path = q / "ConfinedBeam56.csv"
    if path.exists():
        check(path.read_bytes() == body, path)
    else:
        with path.open("xb") as stream:
            stream.write(body)
    print(path.name, len(entries))
    for k in (
        "fcc_MPa",
        "eps_cc",
        "eps_cu",
        "cutoff_fraction",
        "post_peak_gap",
        "M2_min_fcc_MPa",
        "M2_max_fcc_MPa",
        "M2_cover_loss_use",
        "M2_core_limit_use",
        "fcc_if_uniform_db16_MPa",
    ):
        print(k, min(x[k] for x in entries), max((x[k], x["beam"]) for x in entries))


if __name__ == "__main__":
    main()
