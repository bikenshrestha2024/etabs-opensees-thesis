"""Fixed-area P28 brace and connection comparisons. No history solver.
[REF docs/source/components/nbc105/p28_leg.py.md]
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from math import isclose, pi, sqrt
from pathlib import Path

import numpy as np
from scipy.linalg import eigh

from components.nbc105 import p28_history as history
from components.nbc105 import reinforcement_design as rd
from components.nbc105.p28_interaction import rib_section
from components.nbc105.p28_linear import NAMES, require, save
from components.nbc105.rc_section_design import E_STEEL
from components.nonlinear_time_history import buckling_braces as bb
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case
from components.ui.r90_plated_ifc import PINS

OPTIONS = {"R90": (90, 14), "R70": (70, 18), "R84": (84, 15), "Twin": (45, 14)}
FY = 345.0
EXPECTED = bb.EXPECTED_YIELD * FY
MODEL_E = 210000.0
L_MM = 1000 * sqrt(3**2 + 3.8**2)
AREA = 26416.0
HISTORY = Path("07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER")


def detail(name):
    """Section values of one rib option with the common steel area. [REF docs/source/components/nbc105/p28_leg.py.md]"""
    b, t = OPTIONS[name]
    area, inertia = rib_section(b, t)
    require(area == AREA, "four-face area")
    offsets = (-80, 80) if name == "Twin" else (0,)
    # Comparison width is B-3t as in the saved deformation screen.
    flat = 350 - 3 * 16
    gaps = [flat / 2 + offsets[0] - t / 2, flat / 2 - offsets[-1] - t / 2]
    if len(offsets) == 2:
        gaps.append(offsets[1] - offsets[0] - t)
    scale = sqrt(E_STEEL / EXPECTED)
    outstand = b / t / (bb.RIB_WIDTH * scale)
    full = flat / 16 / (bb.WALL_WIDTH * scale)
    free = max(gaps) / 16 / (bb.WALL_WIDTH * scale)
    return {
        "rib": name,
        "projection_mm": b,
        "thickness_mm": t,
        "per_face": len(offsets),
        "offset_mm": abs(offsets[0]),
        "area_mm2": area,
        "inertia_mm4": inertia,
        "largest_flat_if_restrained_mm": max(gaps),
        "flat_use": full,
        "rib_use": outstand,
        "width_unrestrained": max(full, outstand),
        "width_restrained": max(free, outstand),
        "release": "OPEN",
    }


def buckling(stress, slenderness):
    """Column strength in MPa from ANSI/AISC 360-22 §E3. [REF docs/source/components/nbc105/p28_leg.py.md]"""
    fe = pi**2 * E_STEEL / slenderness**2
    return stress * 0.658 ** (stress / fe) if stress <= 2.25 * fe else 0.877 * fe


def face(name, terms=12):
    """Elastic simply-supported sine expansion with sliding centroidal stiffeners. [REF docs/source/components/nbc105/p28_leg.py.md]"""
    width, t = 318.0, 16.0
    section = detail(name) if name else None
    modes = np.arange(1, terms + 1)
    beta = modes * pi / width
    stiffness = E_STEEL * t**3 / (12 * (1 - 0.3**2))
    added = np.zeros((terms, terms))
    area = second = 0.0
    if section:
        b, h = OPTIONS[name]
        area, second = b * h, h * b**3 / 12
        for x in np.linspace(-1, 1, section["per_face"]):
            v = np.sin(beta * (width / 2 + x * section["offset_mm"]))
            added += np.outer(v, v)
    best = (float("inf"), 0)
    for m in range(1, 81):
        alpha = m * pi / L_MM
        elastic = (
            np.diag(stiffness * (alpha**2 + beta**2) ** 2 * width / 2)
            + E_STEEL * second * added * alpha**4
        )
        geometric = alpha**2 * (np.eye(terms) * width * t / 2 + area * added)
        sigma = float(
            eigh(elastic, geometric, eigvals_only=True, subset_by_index=[0, 0])[0]
        )
        best = min(best, (sigma, m))
    return best


def panel(name):
    """Lowest buckling stress of a tube face with the rib option. [REF docs/source/components/nbc105/p28_leg.py.md]"""
    stress, wave = face(name, 24)
    coarse, _ = face(name)
    require(abs(stress / coarse - 1) < 0.005, "unresolved transverse series")
    return {
        "rib": name or "Tube only",
        "ideal_elastic_MPa": stress,
        "half_waves": wave,
        "convergence_pct": 100 * abs(stress / coarse - 1),
        "elastic_over_Fy": stress / FY,
        "release": "ELASTIC ONLY - INELASTIC LIMIT UNKNOWN",
    }


def deformation(name, length, shorter, longer):
    """AISC 342-22 Table C3.4 project comparison. No changed-motion credit. [REF docs/source/components/nbc105/p28_leg.py.md]"""
    d = detail(name)
    slender = length / sqrt(d["inertia_mm4"] / AREA)
    critical = length * buckling(EXPECTED, slender) / E_STEEL
    yield_mm = length * EXPECTED / E_STEEL

    def plastic(rule, reference, condition):
        return (
            bb.LIFE_SAFETY
            * rule[0]
            / d[condition]
            * (slender * sqrt(FY / E_STEEL)) ** rule[1]
            * reference
        )

    out = {}
    for assumption in ("unrestrained", "restrained"):
        key = "width_" + assumption
        capacity = plastic(bb.SHORTENING, critical, key)
        out["plastic_mm_" + assumption] = capacity
        out["shortening_" + assumption] = max(0.0, shorter - critical) / capacity
        out["extension_" + assumption] = max(0.0, longer - yield_mm) / plastic(
            bb.EXTENSION, yield_mm, key
        )
    return dict(
        rib=name,
        clear_mm=length,
        shorter_mm=shorter,
        longer_mm=longer,
        buckling_mm=critical,
        **out,
    )


def connections(name):
    """Supplementary gross force targets, not connection qualification. [REF docs/source/components/nbc105/p28_leg.py.md]"""
    section = detail(name)
    stiffness = AREA * MODEL_E / L_MM / 1000
    target = AREA * EXPECTED / 1000
    expected = min(
        target,
        buckling(EXPECTED, L_MM / sqrt(section["inertia_mm4"] / AREA)) * AREA / 877,
    )
    # Two plates, two hypothetical longitudinal shear lines on each.
    weld = 4 * 150 * (10 / sqrt(2)) * 0.75 * 0.60 * 490 / 1000
    for factor in (18, 6):
        k = factor * stiffness
        for thickness in (40, 45):
            area = 2 * 400 * thickness
            for length in (150, 300, 600):
                gross = 0.9 * area * FY / 1000
                compression = (
                    0.9 * area * buckling(FY, length * sqrt(12) / thickness) / 1000
                )
                pair_k = MODEL_E * area / length / 1000
                yield {
                    "rib": name,
                    "per_end_EA_L": factor,
                    "brace_factor": factor / (factor + 2),
                    "stiffness_end_kN_mm": k,
                    "elastic_end_mm_at_target": target / k,
                    "end_target_kN": target,
                    "compression_target_kN": expected,
                    "unbalanced_apex_30pct_kN": (target - 0.3 * expected) * 3800 / L_MM,
                    "unbalanced_apex_zero_kN": target * 3800 / L_MM,
                    "plates": 2,
                    "width_mm": 400,
                    "t_mm": thickness,
                    "assumed_length_mm": length,
                    "ideal_plate_kN_mm": pair_k,
                    "brace_factor_if_plate_alone": 1 / (1 + 2 * stiffness / pair_k),
                    "tension_use": target / gross,
                    "compression_use": expected / compression,
                    "fillet_limit_kN": weld,
                    "fillet_use": target / weld,
                    "release": "OPEN",
                }


def changed_zones(base, revised):
    """Compare physical segments even when an apex was rezoned. [REF docs/source/components/nbc105/p28_leg.py.md]"""

    def mapped(d):
        result = {}
        for row in d["beams"]:
            for i in row["segments"]:
                require(i not in result, "duplicated frame segment")
                result[i] = row
        return result

    first, second = mapped(base), mapped(revised)
    require(first.keys() == second.keys(), "different segment inventory")
    for i, before in first.items():
        after = second[i]
        require(before["beam"] == after["beam"], "beam reassignment")
        if any(before[k] != after[k] for k in ("top", "bottom", "hoops")):
            yield {
                "index": i,
                "beam": before["beam"],
                "saved_zone": before["zone"],
                "apex_zone": after["zone"],
                "saved_top": str(before["top"]),
                "apex_top": str(after["top"]),
                "saved_bottom": str(before["bottom"]),
                "apex_bottom": str(after["bottom"]),
                "hoops_changed": before["hoops"] != after["hoops"],
            }


def inventory(base, other, study):
    """Brace members of the reference and the trial side by side. [REF docs/source/components/nbc105/p28_leg.py.md]"""
    n = base.root.name
    ref = base.payload
    candidate = other.payload
    skip = {"config_sha256", "frames"}
    require(
        {k: v for k, v in ref.items() if k not in skip}
        == {k: v for k, v in candidate.items() if k not in skip},
        "non-frame change",
    )
    count = 0
    altered = 0
    for before, after in zip(ref["frames"], candidate["frames"], strict=True):
        props = before["properties"]
        if before["category"] != "BRACE" or not props.get("ribs_m"):
            require(before == after, "other frame or damper host changed")
            continue
        count += 1
        if before != after:
            altered += 1
        p = after["properties"]
        require(
            {**before, "properties": p} == after
            and {**props, **{k: p[k] for k in ("ribs_m", "section", "Iy", "Iz")}} == p,
            "unexpected brace change",
        )
        b, t = OPTIONS["R84" if study == "R84" else "R90"]
        area, inertia = rib_section(b, t)
        require(
            tuple(p["ribs_m"]) == (b / 1000, t / 1000)
            and isclose(p["A"] * 1e6, area)
            and isclose(p["E"] / 1000, MODEL_E)
            and all(isclose(p[k] * 1e12, inertia) for k in ("Iy", "Iz"))
            and isclose(after["length"] * 1000, L_MM),
            "brace properties",
        )
    require(count == (0, 20, 0, 56, 36, 112, 72)[NAMES.index(n)], "steel leg count")
    return {
        "study": study,
        "layout": n,
        "model": other.model_sha256,
        "config": other.config_sha256,
        "legs": count,
        "changed": altered,
        "attempts": len(list((other.root / HISTORY).glob("*/Inputs.json"))),
    }


def records(case, study, tables, original):
    """Add the recorded brace movement of the finished runs to the tables. [REF docs/source/components/nbc105/p28_leg.py.md]"""
    for card in sorted((case.root / HISTORY).glob("*/Inputs.json")):
        folder = card.parent
        info = {
            "study": study,
            "layout": case.root.name,
            "run": folder.name,
            "status": "UNFINISHED",
        }
        tables["History"].append(info)
        try:
            saved = history._json(card)
            p = saved["plan"]
            require(
                saved["model_sha256"] == case.model_sha256
                and saved["layout"] == case.root.name
                and saved["config_sha256"] == case.config_sha256
                and p["orientation"] in ("XY", "YX")
                and p["level"] == "NONLINEAR_RC",
                "different run",
            )
            info.update(
                event=p["event"], orientation=p["orientation"], state=p["limit_state"]
            )
            if (folder / "Failed.json").is_file():
                info.update(status="FAILED")
                continue
            d = folder / "Reinforcement_Design.json"
            if study == "R90" and d.is_file():
                original.setdefault(
                    (case.root.name, p["event"], p["orientation"], p["limit_state"]), d
                )
            if study == "Apex" and d.is_file():
                ref = original.get(
                    (case.root.name, p["event"], p["orientation"], p["limit_state"])
                )
                if ref:
                    changes = list(changed_zones(history._json(ref), history._json(d)))
                    info.update(
                        changed_segments=len(changes),
                        changed_spans=len({v["beam"] for v in changes}),
                        original_steel=sha256_file(ref),
                        apex_steel=sha256_file(d),
                    )
                    tables["Apex"].extend({"run": folder.name, **v} for v in changes)
            if not (folder / "Completed.json").is_file():
                continue
            if study == "R84":
                info.update(status="OTHER RIB - NEEDS SEPARATE REVIEW")
                continue
            peaks, _, ribs, _ = history.review(folder, case, info)
            tables["Members"].extend(
                {"study": study, "run": folder.name, **v} for v in peaks
            )
            for item in ribs:
                if item["projection_mm"] != 90:
                    continue
                for name in OPTIONS:
                    use = deformation(
                        name,
                        item["clear_m"] * 1000,
                        item["shorter_mm"],
                        item["longer_mm"],
                    )
                    if name == "R90":
                        require(
                            isclose(
                                item["shortening_use"],
                                use["shortening_restrained"],
                                abs_tol=1e-8,
                            ),
                            "brace length convention",
                        )
                    tables["Excursions"].append(
                        dict(
                            study=study,
                            run=folder.name,
                            status=info["status"],
                            layout=case.root.name,
                            event=p["event"],
                            brace=item["member"],
                            storey=item["storey"],
                            **use,
                        )
                    )
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            RuntimeError,
            IndexError,
        ) as exc:
            info.update(status="REJECTED", error=type(exc).__name__)
            for table in ("Members", "Excursions"):
                tables[table] = [r for r in tables[table] if r["run"] != folder.name]


def weld_effective(length, size):
    """AISC 360-22 J2.2b(d). Positive end-loaded longitudinal fillets. [REF docs/source/components/nbc105/p28_leg.py.md]"""
    require(size > 0 and length >= 4 * size, "short or invalid fillet")
    if length > 300 * size:
        return 180 * size
    return min(1.0, 1.2 - 0.002 * length / size) * length


def development(clear, annex, count):
    """Optimistic length needed if four independent paths were available. [REF docs/source/components/nbc105/p28_leg.py.md]"""
    require(
        isclose(annex, 1.1 * 1.25 * FY * AREA / 1000),
        "different stored Annex B sensitivity",
    )
    for label, target in (
        ("F2 expected", EXPECTED * AREA / 1000),
        ("Annex B saved", annex),
    ):
        for w in (8, 10, 12, 14):
            # Filler-only shear at FEXX 490 MPa, phi=.75, no directionality credit.
            per_mm = 4 * 0.75 * 0.60 * 490 * w / sqrt(2) / 1000
            # Four assumed independent shear planes in 16 mm base metal.
            shear_per_mm = 4 * 0.6 * FY * 16 / 1000
            nominal = target / per_mm
            # Solve beta*L = nominal on the increasing branch through 300w.
            required = None
            if nominal <= 180 * w:
                required = (
                    nominal
                    if nominal <= 100 * w
                    else (1.2 - sqrt(max(0.0, 1.44 - 0.008 * nominal / w))) * w / 0.004
                )
                require(isclose(weld_effective(required, w), nominal), "weld inversion")
            lower = target / shear_per_mm
            required = max(required, lower) if required is not None else None
            for available, zone in (
                (150.0, "IFC overlap"),
                (clear * 3 / 8, "reserve middle quarter"),
                (clear / 2, "zero centre gap"),
            ):
                effective = weld_effective(available, w)
                yield_capacity = available * shear_per_mm
                yield_use = target / yield_capacity
                # Minimum base metal Fu for J4-4 assuming unperforated shear planes.
                min_fu = target * 1000 / (0.75 * 0.6 * 4 * 16 * available)
                yield {
                    "criterion": label,
                    "target_kN": target,
                    "leg_count": count,
                    "clear_mm": clear,
                    "leg_mm": w,
                    "envelope": zone,
                    "available_each_end_mm": available,
                    "effective_mm": effective,
                    "weld_effective_needed_mm": nominal,
                    "base_yield_needed_mm": lower,
                    "lower_bound_each_end_mm": required,
                    "clear_after_two_ends_mm": clear - 2 * required
                    if required
                    else None,
                    "fillet_use": target / (per_mm * effective),
                    "tube_shear_yield_use": yield_use,
                    "minimum_Fu_MPa_no_holes": min_fu,
                    "length_screen": "SATURATED"
                    if required is None
                    else "SHORT"
                    if available < required
                    else "LENGTH ONLY",
                    "release": "OPEN - RIB CONFLICT AND TUBE PATH",
                }


def build(root, out):
    """Write the brace and connection tables. [REF docs/source/components/nbc105/p28_leg.py.md]"""
    root = Path(root).resolve()
    out = Path(out)
    out.mkdir(exist_ok=True, parents=True)
    tables = defaultdict(list)
    tables["Sections"] = [detail(n) for n in OPTIONS]
    tables["Connections"] = [row for n in OPTIONS for row in connections(n)]
    tables["Panel"] = [panel(n) for n in (None, *OPTIONS)]
    lengths = Counter()
    original = {}
    for n in NAMES:
        case = load_case(root / n)
        require(
            PINS[n][:2] == (case.model_sha256, case.config_sha256), "wrong P28 source"
        )
        design = history._json(rd.latest_design(case.root, case.model_sha256))
        for v in design["braces"]:
            lengths[
                round(v["effective_length_m"] * 1000, 6), round(v["connection_kN"], 6)
            ] += 1
        for study, parent in (
            ("R90", root),
            ("R84", root.with_name(root.name.replace("R90x14", "R84x15"))),
            ("Apex", root.with_name(root.name + "_Apex")),
        ):
            if not (parent / n).is_dir():
                continue
            model = case if parent == root else load_case(parent / n)
            tables["Inventory"].append(inventory(case, model, study))
            records(model, study, tables, original)
    require(sum(lengths.values()) == 296, "incomplete steel leg population")
    tables["Development"] = [
        r
        for (clear, annex), count in lengths.items()
        for r in development(clear, annex, count)
    ]
    for k in ("History", "Members", "Excursions", "Apex", "Inventory"):
        history._write(out / (k + ".csv"), tables[k])
    for k in ("Sections", "Connections", "Panel", "Development"):
        save(out / (k + ".csv"), tables[k])
    return tables


if __name__ == "__main__":
    from components.validation.report_folder import TOGETHER, reports_root

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    directory = (
        reports_root(args.root.resolve() / "M0") / TOGETHER / "P28_joint" / "Leg"
    )
    print({k: len(v) for k, v in build(args.root, directory).items()})
