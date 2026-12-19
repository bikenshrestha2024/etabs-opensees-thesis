"""Offline six-component ETABS/OpenSees common-origin reaction comparison.

Requires *mapped and solved* native results for the same source and case.
ETABS object JointReact is not assumed equivalent to an internal analysis joint.
This module never changes supports, shell formulation or frame end offsets.

Input JSON: {"source": {"edb_sha256": "...", "model_sha256": "...",
"case": "1. DL + LL", "force_unit": "kN", "length_unit": "m",
"coordinate_system": "GLOBAL", "reaction_level": "ANALYSIS_JOINT",
"native_restraints_verified": true},
"origin_m": [0,0,0],
"etabs": [{"id": "...", "xyz_m": [x,y,z], "reaction": [Fx,Fy,Fz,Mx,My,Mz]}],
"opensees": [{"id": "...", "xyz_m": [...], "reaction": [...]}],
"map": [{"etabs": "...", "opensees": "...", "group": "PRIMARY_32"}]}

Other groups are WALL_TRANSFER_44 and EXTRA_21. A missing mapped solver
reaction is NOT replaced with zero. Moments are kN*m about the same origin.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

DOF = ("FX_kN", "FY_kN", "FZ_kN", "MX_kNm", "MY_kNm", "MZ_kNm")
GROUPS = ("PRIMARY_32", "WALL_TRANSFER_44", "EXTRA_21")


def _vector(v, length, name):
    if not isinstance(v, (list, tuple)) or len(v) != length:
        raise ValueError(name + " must have " + str(length) + " entries")
    if any(isinstance(x, bool) for x in v):
        raise ValueError(name + " contains boolean")
    try:
        result = [float(x) for x in v]
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(name + " contains nonnumeric values") from exc
    if not all(math.isfinite(x) for x in result):
        raise ValueError(name + " contains nonfinite values")
    return result


def _node_id(value, name):
    if isinstance(value, str) and value.strip():
        return value.strip()
    if type(value) is int and value > 0:
        return str(value)
    raise ValueError(name + " requires a nonempty text or positive integer node ID")


def _index(rows, name):
    if not isinstance(rows, list) or not rows:
        raise ValueError(name + " requires nonempty records")
    found = {}
    for row in rows:
        tag = _node_id(row.get("id"), name)
        if tag in found:
            raise ValueError(name + " has duplicate node IDs")
        found[tag] = {
            "xyz": _vector(row.get("xyz_m"), 3, name + " coordinates"),
            "reaction": _vector(row.get("reaction"), 6, name + " reactions"),
        }
    return found


def _resultant(row, origin):
    xyz = row["xyz"]
    f = row["reaction"][:3]
    m = row["reaction"][3:]
    x, y, z = (xyz[i] - origin[i] for i in range(3))
    return [*f, m[0] + y*f[2] - z*f[1],
            m[1] + z*f[0] - x*f[2],
            m[2] + x*f[1] - y*f[0]]


def _sum(vectors):
    vectors = list(vectors)
    return [math.fsum(v[i] for v in vectors) for i in range(6)]


def _pointwise_metrics(items):
    """Return componentwise local and common-origin mismatch statistics.

    Args:
        items: Mapped records with local and translated signed residuals.
    Returns:
        Six ordered component values for each metric; empty groups use None.
    References:
        [REF docs/source/components/validation/reaction_common_cut.py.md]
    Limitations:
        No acceptance thresholds are inferred. Local nodal moments and
        common-origin moments are distinct physical quantities.
    """
    result = {}
    for name, key in (("local", "reaction_delta"), ("common_origin", "delta")):
        if not items:
            result[name] = None
            continue
        signed, maximum, rms, critical = [], [], [], []
        for values in zip(*(row[key] for row in items), strict=True):
            magnitudes = tuple(map(abs, values))
            scale = max(magnitudes)
            # Keep the first mapped pair when absolute residuals tie.
            index = magnitudes.index(scale)
            signed.append(math.fsum(values))
            maximum.append(scale)
            # Scaling avoids overflow from squaring large finite residuals.
            rms.append(scale * math.sqrt(math.fsum(
                (value / scale) ** 2 for value in values) / len(values))
                if scale else 0.0)
            critical.append({"etabs_id": items[index]["etabs_id"],
                             "opensees_id": items[index]["opensees_id"]})
        result[name] = {"signed_sum": signed, "max_abs": maximum,
                        "rms": rms, "critical_pair": critical}
    return result


def compare_common_cut(payload, *, expected_primary_count=32,
                       expected_transfer_count=44):
    """[REF docs/source/components/validation/reaction_common_cut.py.md]
    Compare mapped six-DOF support reactions, not force-only equilibrium.

    Do not issue a structural-equivalence PASS even with exact numerical
    agreement: analysis-mesh topology and stiffness require external review.
    """
    source = payload.get("source", {})
    required = ("edb_sha256", "model_sha256", "case", "force_unit",
                "length_unit", "coordinate_system", "reaction_level",
                "native_restraints_verified")
    if not isinstance(source, dict) or any(k not in source for k in required):
        raise ValueError("Missing native source provenance fields")
    for key in ("edb_sha256", "model_sha256"):
        value = source[key]
        if not isinstance(value, str) or len(value) != 64 or any(
                c not in "0123456789abcdefABCDEF" for c in value):
            raise ValueError("Missing exact SHA256 for " + key)
    if source["case"] != "1. DL + LL":
        raise ValueError("Comparison case must be 1. DL + LL")
    if any(source[k] != v for k, v in
           (("force_unit", "kN"), ("length_unit", "m"),
            ("coordinate_system", "GLOBAL"))):
        raise ValueError("Unit or coordinate mismatch")
    if source["reaction_level"] not in ("ANALYSIS_JOINT", "OBJECT_JOINT"):
        raise ValueError("Explicit ETABS reaction level required")
    if type(source["native_restraints_verified"]) is not bool:
        raise ValueError("Native restraint verification must be boolean")
    origin = _vector(payload.get("origin_m"), 3, "origin")
    etabs, opensees = _index(payload.get("etabs"), "ETABS"), _index(
        payload.get("opensees"), "OpenSees")
    mappings = payload.get("map")
    if not isinstance(mappings, list) or not mappings:
        raise ValueError("Mappings are mandatory")
    paired_etabs, paired_os, records = set(), set(), []
    for m in mappings:
        a = _node_id(m.get("etabs"), "ETABS mapping")
        b = _node_id(m.get("opensees"), "OpenSees mapping")
        group = m.get("group")
        if group not in GROUPS or not a or not b:
            raise ValueError("Invalid group or node mapping")
        if a in paired_etabs or b in paired_os:
            raise ValueError("Duplicate or many-to-one node mapping")
        if a not in etabs or b not in opensees:
            raise ValueError("Unmapped/absent solved reaction cannot become zero")
        paired_etabs.add(a)
        paired_os.add(b)
        ra, rb = etabs[a], opensees[b]
        if max(abs(x-y) for x,y in zip(ra["xyz"], rb["xyz"])) > 1e-6:
            raise ValueError("Mapped node coordinates differ; do not pair by label")
        a6 = _vector(_resultant(ra, origin), 6, "ETABS common-origin resultant")
        b6 = _vector(_resultant(rb, origin), 6, "OpenSees common-origin resultant")
        delta = _vector([y-x for x,y in zip(a6,b6)], 6, "common-origin residual")
        local_delta = _vector([y-x for x,y in zip(ra["reaction"], rb["reaction"])],
                              6, "local nodal residual")
        records.append({"group": group, "etabs_id": a, "opensees_id": b,
                        "etabs_resultant": a6, "opensees_resultant": b6,
                        "delta": delta, "reaction_delta": local_delta})
    if len(paired_etabs) != len(etabs) or len(paired_os) != len(opensees):
        raise ValueError("Input contains reactions without unique mappings")
    counts = {g: sum(x["group"] == g for x in records) for g in GROUPS}
    if counts["PRIMARY_32"] != expected_primary_count or counts[
            "WALL_TRANSFER_44"] != expected_transfer_count:
        raise ValueError("Expected primary/transfer mapping counts do not match")
    metrics = {}
    for group in (*GROUPS, "ALL_MAPPED"):
        items = records if group == "ALL_MAPPED" else [
            x for x in records if x["group"] == group]
        a = _sum(x["etabs_resultant"] for x in items)
        b = _sum(x["opensees_resultant"] for x in items)
        delta = [y-x for x,y in zip(a,b)]
        metrics[group] = {"count": len(items), "etabs": a,
                          "opensees": b, "difference": delta,
                          "sum_abs_local_delta": [math.fsum(abs(x["reaction_delta"][j])
                              for x in items) for j in range(6)],
                          "pointwise": _pointwise_metrics(items)}
    result = {
        "status": "NUMERICAL_DIAGNOSTIC_ONLY_NOT_STRUCTURAL_ACCEPTANCE",
        "source": source, "origin_m": origin, "groups": metrics,
        "records": records,
        "unresolved": [
            "Verify ETABS analysis-joint versus object-joint reaction recovery",
            "Verify native ETABS internal auto-mesh edge and MPC force transfers",
            "Verify six-DOF common physical wall-base cut and frame end sections",
            "Verify stiffness, diaphragm connectivity and gravity load paths",
        ],
    }
    if source["reaction_level"] != "ANALYSIS_JOINT":
        result["unresolved"].append(
            "ETABS OBJECT_JOINT reactions cannot prove analysis-level support force attribution")
    if not source["native_restraints_verified"]:
        result["unresolved"].append("Native six-DOF restraints not independently verified")
    return result



def compare_ablation(cases, *, expected_primary_count=32,
                     expected_transfer_count=44):
    """[REF docs/source/components/validation/reaction_common_cut.py.md]
    Compare four independently solved configurations without tuning weights.

    Each case uses the same source EDB, joint map and native ETABS reference,
    but a separately hashed OpenSees model. Scenario effects are reported,
    not interpreted as proof of ETABS physical equivalence.
    """
    names = ("baseline", "wall_mesh_only", "end_zones_only", "combined")
    if not isinstance(cases,dict) or set(cases)!=set(names):
        raise ValueError("All four explicit ablation cases are mandatory")
    results={}
    original_etabs=None
    original_mapping=None
    original_origin=None
    original_source=None
    model_hashes=set()
    for name in names:
        data=cases[name]
        current=compare_common_cut(data,
            expected_primary_count=expected_primary_count,
            expected_transfer_count=expected_transfer_count)
        source=current["source"]
        fingerprint=(source["edb_sha256"],source["case"],
                     source["reaction_level"],source["native_restraints_verified"])
        mappings=tuple((m["etabs"],m["opensees"],m["group"]) for m in data["map"])
        source_nodes=tuple(sorted((row["id"],tuple(row["xyz_m"]),
                                    tuple(row["reaction"])) for row in data["etabs"]))
        if original_source is None:
            original_etabs=source_nodes
            original_mapping=mappings
            original_origin=tuple(current["origin_m"])
            original_source=fingerprint
        elif (fingerprint!=original_source or source_nodes!=original_etabs
              or mappings!=original_mapping or tuple(current["origin_m"])!=original_origin):
            raise ValueError("Ablations must have identical ETABS reference, origin and node map")
        # A new model fingerprint is expected for every intentionally distinct
        # mesh/end-zone configuration, even when numerical output is unchanged.
        model_sha=source["model_sha256"]
        if model_sha in model_hashes:
            raise ValueError("Ablation cases reuse assembled-model SHA256")
        model_hashes.add(model_sha)
        groups=current["groups"]
        results[name]={
            "model_sha256":model_sha,
            "group_metrics":groups,
            "l1_primary_FZ_kN":groups["PRIMARY_32"]["sum_abs_local_delta"][2],
            "l1_total_FZ_kN":groups["ALL_MAPPED"]["sum_abs_local_delta"][2],
            "signed_total_FZ_kN":groups["ALL_MAPPED"]["difference"][2],
        }
    baseline=results["baseline"]
    for name in names:
        item=results[name]
        item["primary_l1_change_from_baseline_kN"]=(
            item["l1_primary_FZ_kN"]-baseline["l1_primary_FZ_kN"])
        item["worsens_primary_l1"]=(
            item["primary_l1_change_from_baseline_kN"]>0)
    return {
        "status":"FOUR_CASE_NUMERICAL_ABLATION_ONLY_PHYSICAL_CAUSE_UNVERIFIED",
        "source_edb_sha256":original_source[0],
        "scenarios":results,
        "warning":"Do not select the minimum L1 discrepancy as the physical model; "
                  "verify shell formulation, edge MPCs, end-zone locations and native "
                  "physical base-cut moments independently.",
    }


def export_report(payload_path, output_dir):
    """[REF docs/source/components/validation/reaction_common_cut.py.md]
    Save JSON + CSV under requested output directory with source hash."""
    inp = Path(payload_path)
    payload = json.loads(inp.read_text(encoding="utf-8-sig"))
    result = compare_common_cut(payload)
    result["input_sha256"] = hashlib.sha256(inp.read_bytes()).hexdigest()
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "Reaction_Six_DOF_Common_Cut.json").write_text(
        json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    fields = ["group", "etabs_id", "opensees_id", *(
        prefix + dof for prefix in ("ETABS_", "OpenSees_", "Difference_", "Local_Difference_")
        for dof in DOF)]
    with (out / "Reaction_Six_DOF_Common_Cut.csv").open(
            "w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for record in result["records"]:
            row = {k: record[k] for k in fields[:3]}
            for prefix, values in (("ETABS_",record["etabs_resultant"]),
                                   ("OpenSees_",record["opensees_resultant"]),
                                   ("Difference_",record["delta"]),
                                   ("Local_Difference_",record["reaction_delta"])):
                row.update({prefix+dof:v for dof,v in zip(DOF,values)})
            writer.writerow(row)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_json")
    parser.add_argument("output_dir")
    args = parser.parse_args()
    print(json.dumps(export_report(args.source_json, args.output_dir)["groups"],
                     indent=2))
