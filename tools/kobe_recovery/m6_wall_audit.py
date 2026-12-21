"""Verify archived M6 wall inputs without loading a solver or running builder scripts.

[REF M6_FRAME_WALL_REVIEW.md]
[REF components/nonlinear_time_history/material_source_sets.py peer_single_source]
[REF components/nonlinear_time_history/core_wall_history.py _define_layered_wall]
"""

import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from components.nonlinear_time_history import material_source_sets as cards

# Reviewed Export 5 Direct inputs. An altered file set requires a new source review.
LOCK = "214eba94c55b4ce425311b5271f869294f90985cf79a3249ea18ad0a9def0cab"
MODEL = "model/OpenSees_Complete_Model_Data_V118.json"
MAP = "model/OpenSees_Complete_Element_Map_V118.json"
GENERIC = "model/Research_Material_Assignment_V161.json"
PANELS = "Confined_Wall_Panels.json"
TRANSFER = "Layered_Core_Transfer.json"
DEMAND = "M6_Coupling_Research_Demand.json"
ASSEMBLY = "Native_Assembly_And_Gravity.json"
CAGES = "Wall_Confinement_Mander_Peak_Trials.csv"
ZONES = "Export5_Kolozvari_Conditional_Wall_Boundaries.json"
DRIVER = "Run_M6_Graded_Kobe_Diagnostic.py"
COMMON = (MODEL, MAP, GENERIC, PANELS, TRANSFER, DEMAND)
SOURCES = (
    "components/sections/verified_source_values.py",
    "components/nbc105/constants.py",
    "components/nonlinear_time_history/material_source_sets.py",
    "components/nonlinear_time_history/core_wall_history.py",
    "components/nonlinear_time_history/coupling_beam_probe.py",
    "components/validation/parameter_studies.py",
    "components/nonlinear_time_history/runner_and_gui.py",
    "components/nonlinear_time_history/energy_balance.py",
    "Material_Catalog/PEER_Web_ConcreteCM.json",
    "Material_Catalog/PEER_Web_SteelMPF.json",
    "Material_Catalog/PEER_Web_ESFI_Patch.json",
)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fingerprint(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def sources(direct, repo):
    one = direct.parents[3]
    rd = one.parents[2] / "Export5_RC_Detailing"
    paths = {
        "history.py": one / "RevisionDriver/history.py",
        "Regular_M0_History.py": one.parent / "Regular_M0_History.py",
        **{
            k: rd / k
            for k in (
                CAGES,
                ZONES,
                DRIVER,
                "Run_Export5_Confined_Layered_Wall.py",
                "Run_Export5_Layered_Core_Transfer.py",
            )
        },
        **{k: repo / k for k in SOURCES},
    }
    files = {k: digest(p) for k, p in paths.items()}
    for axis in ("XY", "YX"):
        files[axis + "/" + ASSEMBLY] = digest(direct / axis / ASSEMBLY)
        for k in COMMON:
            sha = digest(direct / axis / k)
            require(files.setdefault(k, sha) == sha, "XY and YX differ at " + k)
    return rd, files


def close(actual, target, label):
    require(
        math.isclose(actual, target, abs_tol=1e-11, rel_tol=1e-10),
        "Mismatched " + label,
    )


def verify_section(row, cage, thickness, ec, steel_ratio):
    """Recompute the core and recover combined steel thickness from the receipt."""
    fraction = row["covered_panel_width_fraction"]
    core = row["effective_core_depth_m"]
    outer = row["outer_concrete_each_m"]
    require(
        0 < fraction <= 1 + 1e-9
        and core > 0
        and outer > 0
        and row["ultimate_strain_verified"] is False,
        "Invalid boundary panel",
    )
    close(row["total_thickness_m"], thickness, "thickness")
    close(
        core,
        thickness * min(1.0, fraction) * float(cage["core_area_fraction"]),
        "core depth",
    )
    fc = float(cage["confined_fcc_mpa"])
    eps = float(cage["confined_eps_cc"])
    close(row["confined_peak_mpa"], fc, "confined peak")
    close(row["confined_peak_strain"], eps, "confined strain")
    close(row["confined_initial_modulus_mpa"], ec, "core modulus")
    close(row["compression_shape"], ec / (ec - fc / eps), "compression shape")
    steel = thickness - core - 2 * outer
    close(steel, thickness * steel_ratio, "steel thickness")
    return fraction, steel


def comparison(assignment, peer):
    """Distinguish the generic assignment from calls in the replacement shell factory."""
    (region,) = assignment["wall_regions"]
    bars = region["reinforcement"]
    web = peer["fsam_panels"]["web"]
    pairs = {
        "fc_magnitude_mpa": (
            -assignment["wall_concrete"]["fpcc"],
            -peer["wall_concrete"]["fpcc"],
        ),
        "Ec_mpa": (assignment["wall_concrete"]["Ec"], peer["wall_concrete"]["Ec"]),
        "fy_mpa": (assignment["wall_steel"]["fyp"], peer["wall_steel"]["fyp"]),
        "rho_x": (bars["fsam_rouX_horizontal"], web["rho_x"]),
        "rho_y": (bars["fsam_rouY_vertical"], web["rho_y"]),
    }
    pairs["steel_equivalent_mm"] = [
        region["thickness_m"] * 1000 * (x + y)
        for x, y in zip(pairs["rho_x"], pairs["rho_y"], strict=True)
    ]
    return {
        key: {"generic": x, "derived": y, "derived_minus_generic": y - x}
        for key, (x, y) in pairs.items()
    }


def panel_check(folder, rd, peer):
    """Independent conservation check on the area of the remeshed boundary strips."""
    with (rd / CAGES).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    cages = {r["source_wall"]: r for r in rows}
    zones = read(rd / ZONES)
    target = Counter()
    for z in zones["panels"]:
        target[z["source_object"]] += z["height_m"] * sum(
            right - left for left, right in z["boundary_intervals_m"]
        )
    require(
        len(cages) == len(rows) == 275 and cages.keys() == target.keys(),
        "Cage/zone mismatch",
    )
    # Read the compact V118 geometry section only. Its byte identity was checked first.
    with (folder / MODEL).open("rb") as f:
        raw = f.read(14 * 1024**2).decode()
    decoder = json.JSONDecoder()
    nodes, _ = decoder.raw_decode(raw, raw.index('"nodes":') + 8)
    shells, _ = decoder.raw_decode(raw, raw.index('"shells":') + 9)
    del raw
    mapping = read(folder / MAP)
    openings = {r["object"] for r in read(folder / DEMAND)["lintels"]}
    panels = read(folder / PANELS)["panel_assignments"]
    transfer = read(folder / TRANSFER)
    require(
        len(transfer["wall_tags"]) == 4250
        and len(openings) == 100
        and len(panels) == transfer["confined_boundary_panel_count"] == 3000
        and len({r["section_tag"] for r in panels.values()}) == 3000,
        "Unexpected section inventory",
    )
    web = peer["fsam_panels"]["web"]
    steel_ratio = web["rho_x"] + web["rho_y"]
    areas = {}
    tags = set()
    steel = []
    for e in shells:
        k = e["object"]
        if e["category"] != "SHEAR WALL" or k in openings:
            continue
        a = areas.setdefault(
            k,
            {
                "panels": 0,
                "boundary_panels": 0,
                "wall_area_m2": 0.0,
                "boundary_area_m2": 0.0,
            },
        )
        tag = mapping["AREA:" + k][a["panels"]]
        require(tag not in tags, "Repeated panel tag")
        tags.add(tag)
        x, y, _, w = (nodes[str(n)] for n in e["nodes"])
        area = math.dist(x, y) * math.dist(x, w)
        props = e["properties"]
        require(area > 0 and props["thickness"] == 0.6, "Invalid wall geometry")
        a["panels"] += 1
        a["wall_area_m2"] += area
        row = panels.get(str(tag))
        if row is not None:
            require(row["source_wall"] == k, "Wrong wall object")
            coverage, depth = verify_section(
                row, cages[k], props["thickness"], props["E"] / 1000, steel_ratio
            )
            a["boundary_panels"] += 1
            a["boundary_area_m2"] += coverage * area
            steel.append(1000 * depth)
    require(
        areas.keys() == target.keys()
        and tags == set(transfer["wall_tags"])
        and len(steel) == len(panels),
        "Incomplete coverage",
    )
    for k, a in areas.items():
        close(a["boundary_area_m2"], target[k], "boundary area of " + k)
        a["source_boundary_area_m2"] = target[k]
        a["confined_peak_mpa"] = float(cages[k]["confined_fcc_mpa"])
    totals = {
        "wall_objects": len(areas),
        "boundary_panels": len(steel),
        "web_panels": len(tags) - len(steel),
        "wall_area_m2": math.fsum(a["wall_area_m2"] for a in areas.values()),
        "boundary_area_m2": math.fsum(a["boundary_area_m2"] for a in areas.values()),
        "boundary_steel_mm_min_max": [min(steel), max(steel)],
        "cage_cylinder_base_mpa": sorted(
            {float(c["nominal_cylinder_fco_mpa"]) for c in rows}
        ),
        "cage_hoop_fy_mpa": sorted(
            {float(c["carbon_steel_hoop_fy_mpa"]) for c in rows}
        ),
        "cages_without_ultimate_strain": sum(
            not c["ultimate_compression_strain"] for c in rows
        ),
        "boundary_map_model_sha256": zones["model_sha256"],
    }
    return totals, areas


def same_card_source(key, current, worker):
    """Allow the reviewed additive NBC definitions only for this pinned pair."""
    current = current.replace(b"\r\n", b"\n")
    worker = worker.replace(b"\r\n", b"\n")
    return current == worker or (
        key == "components/nbc105/constants.py"
        and hashlib.sha256(current).hexdigest()
        == "102bac73e091b820e4f7e9fdc0533b22d36f2ddbfac241b81687a6b9f18d62b2"
        and hashlib.sha256(worker).hexdigest()
        == "7588e072f3daf61923b0171edb902113e61ac083a802ac44007006371788c778"
    )


def audit(direct, repo):
    direct, repo = direct.resolve(), repo.resolve()
    rd, files = sources(direct, repo)
    require(fingerprint(files) == LOCK, "Unreviewed source or archive fingerprint")
    # Compare the pure checked-in card factory with the pinned worker before use.
    local = Path(__file__).resolve().parents[2]
    for module, key in ((cards, SOURCES[2]), (cards.register, SOURCES[0])):
        require(
            Path(module.__file__).resolve() == local / key, "Unexpected material import"
        )
    for k in (*SOURCES[:3], *SOURCES[-3:]):
        require(
            same_card_source(k, (local / k).read_bytes(), (repo / k).read_bytes()),
            "Different card source " + k,
        )
    for axis in ("XY", "YX"):
        scope = read(direct / axis / ASSEMBLY)["scope"]
        require(
            scope["orientation"] == axis
            and scope["layout"] == "M6"
            and scope["model_sha256"] == files[MODEL]
            and scope["input_sha256"] == files[DEMAND]
            and scope["builder_sha256"] == files["history.py"]
            and scope["driver_sha256"] == files[DRIVER]
            and scope["recovery_sha256"] == files[SOURCES[6]]
            and scope["energy_sha256"] == files[SOURCES[7]]
            and scope["wall_panels"] == 4250
            and scope["boundary_panels"] == 3000,
            "Unexpected Direct scope",
        )
    # The six common artifacts have identical byte digests in both orientations.
    folder = direct / "XY"
    assignment = read(folder / GENERIC)
    demand = read(folder / DEMAND)
    require(
        assignment["serialized_model_sha256"]
        == demand["model_data_sha256"]
        == read(folder / TRANSFER)["model_sha256"]
        == files[MODEL]
        and assignment["material_overrides"] == demand["wall_research_overrides"]
        and assignment["source_card_sha256"]["material_source_sets.py"]
        == files[SOURCES[2]]
        and assignment["source_card_sha256"]["PEER_Web_ESFI_Patch.json"]
        == files[SOURCES[-1]],
        "Mismatched material provenance",
    )
    peer = cards.peer_single_source()
    compare = comparison(assignment, peer)
    totals, areas = panel_check(folder, rd, peer)
    require(
        all(abs(x["derived_minus_generic"]) > 1e-9 for x in compare.values()),
        "Expected archived discrepancy",
    )
    return {
        "status": "WALL_INPUT_DISCREPANCY",
        "orientations": ["XY", "YX"],
        "common_files": list(COMMON),
        "lock_sha256": LOCK,
        "sha256": files,
        "comparison": compare,
        "totals": totals,
        "areas": areas,
        "scope": [
            "Counts are per orientation. Identical XY and YX inputs are evaluated once.",
            "Derived web and outer-layer values follow the reviewed replacement factory and PEER specimen card.",
            "Panel records independently constrain combined steel thickness only. Core peaks use the separate cage trials.",
            "The predecessor boundary map uses a different mesh. Width coverage is checked by summed area per source wall.",
            "No live material argument trace, full historical dependency manifest or original EDB digest. No solver or acceptance check.",
        ],
    }


def publish(direct, report):
    path = direct / "Window_245_345" / "Wall_Audit.json"
    require(
        path.resolve() == direct.resolve() / "Window_245_345" / path.name,
        "Redirected report path",
    )
    data = json.dumps(report, allow_nan=False, sort_keys=True, indent=2) + "\n"
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(data)
    return path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("direct", type=Path)
    p.add_argument("--worker-repo", type=Path, required=True)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    result = audit(args.direct, args.worker_repo)
    if args.write:
        print(publish(args.direct, result))
    else:
        print(json.dumps(result, allow_nan=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
