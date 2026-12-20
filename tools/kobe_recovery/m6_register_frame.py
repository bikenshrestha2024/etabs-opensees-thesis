"""Read Direct RC, brace and damper inputs without importing a solver.

[REF components/sections/definitions.py, components/model/assembly.py]
[REF m6_checks.py screen_group, m6_results.py check_extender]
"""

import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from components.sections.column_confinement_option import ASSUMPTIONS
from components.sections.definitions import rectangular_torsion_J
from components.sections.mander_confinement import (
    rectangular_confinement_from_detailing,
)

if __package__:
    from . import m6_member_history as members
    from .m6_checks import selected
    from .m6_results import check_extender
else:
    import m6_member_history as members
    from m6_checks import selected
    from m6_results import check_extender

MAT = "model/Research_Material_Assignment_V161.json"
CONFIG = "model/OpenSees_Complete_Model_Config_V118.json"
DEMAND = "M6_Coupling_Research_Demand.json"
DEVICE = "Native_Device_Assignment.json"
ASSEMBLY = "Native_Assembly_And_Gravity.json"
DEFS = "components/sections/definitions.py:178–255"
BUILD = "components/model/assembly.py:1914–1947"
SIZING = "SharedPair/Sizing/"
PLAN = SIZING + "Plan.json"
EXT = SIZING + "Sensitivity/Extender.json"
TEST = "Test only"
DERIVED = "Active · derived"
MISSING = "Missing"
MODAL = "Tested · reduced Kobe only, outside Direct"
CAGE = "Trial detailing informed by preliminary ETABS force summaries and NBC provisions. Drawings and capacity checks remain open."
TIE = "Trial cage with perimeter bars engaged. Legs and spacing are assumptions to verify at joints and along spans."


def _read(path):
    return json.loads(path.read_bytes())


def _sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _check(ok, message):
    if not ok:
        raise ValueError("Frame register · " + message)


def _trial(t):
    expected = {
        "dt_s": 0.01,
        "tolerance": 1e-7,
        "max_iterations": 24,
        "max_depth": 7,
        "algorithm": "Newton",
        "test": "NormDispIncr",
    }
    _check(
        expected.items() <= t.items() and "full_step_max_iterations" not in t,
        "expected Direct 10/24",
    )


def _pair(direct):
    xy = direct / "XY"
    config = _read(xy / CONFIG)
    mat = _read(xy / MAT)
    devices = _read(xy / DEVICE)
    demand = _read(xy / DEMAND)
    model = mat["serialized_model_sha256"]
    _check(
        demand["model_data_sha256"] == devices["model_sha256"] == model
        and demand["frame_detailing_trial"] == mat["frame_detailing_trial"],
        "model or detailing mismatch",
    )
    for axis in ("XY", "YX"):
        folder = direct / axis
        native = _read(folder / ASSEMBLY)
        s = native["scope"]
        _trial(native["step_trial"])
        _check(
            s["orientation"] == axis
            and not s.get("wall_control")
            and s["motion"]["event"] == "Kobe"
            and native["step_trial"]["adaptive_halving"] is True
            and native["step_trial"]["forced_microsteps"] is False
            and s["model_sha256"] == model
            and s["input_sha256"]
            == _sha(xy / DEMAND)
            == _sha(folder / DEMAND)
            == _sha(folder / "model/ETABS_Research_Hinge_Inputs.json")
            and _sha(folder / CONFIG) == demand["model_config_sha256"]
            and _read(folder / MAT) == mat
            and _read(folder / DEVICE) == devices,
            f"{axis} assignment, orientation or input mismatch",
        )
        members.inventory(folder, _read(folder / members.MAPPING))
        types = native["damping"]["element_types"]
        excluded = native["damping"]["excluded_element_types"]
        _check(
            types["ForceBeamColumn3d"] == 5550
            and all(
                types[k] == excluded[k] == n
                for k, n in (("CorotTruss", 72), ("TwoNodeLink", 40))
            ),
            f"{axis} element count or damping exclusion mismatch",
        )
    groups = defaultdict(list)
    for e in members._geometry(xy / members.MODEL, model)["frames"]:
        brace = e["category"] == "BRACE"
        _check(
            all(e[k] is brace for k in ("hinged_brace", "release_i", "release_j")),
            "unexpected release",
        )
        groups[e["category"], e["properties"]["section"]].append(e)
    _check(
        sum(len(g) for (cat, _), g in groups.items() if cat in ("BEAM", "COLUMN"))
        == 5550
        and all(
            all(f["properties"] == g[0]["properties"] for f in g)
            for g in groups.values()
        ),
        "unexpected frame mix",
    )
    return groups, config, mat, devices


def _calculate(q, record):
    t = record["detailing"]
    x = t.get("legs_x", t.get("horizontal_legs"))
    y = t.get("legs_y", t.get("vertical_legs"))
    eu = record.get("assumed_hoop_ultimate_strain", ASSUMPTIONS["hoop_ultimate_strain"])
    result = rectangular_confinement_from_detailing(
        width_mm=q["width_mm"],
        depth_mm=q["depth_mm"],
        cover_mm=q["cover_mm"],
        hoop_diameter_mm=q["tie_diameter_mm"],
        hoop_spacing_mm=t["hoop_spacing_mm"],
        longitudinal_bar_diameter_mm=q["bar_diameter_mm"],
        bars_along_width=int(q["bars_along_y"]),
        bars_along_depth=int(q["bars_along_z"]),
        legs_x=x,
        legs_y=y,
        fco_mpa=q["cover_fc_mpa"],
        fyh_mpa=record["assumed_hoop_yield_mpa"],
        eps_co=abs(q["cover_epsc0"]),
        hoop_ultimate_strain=eu,
        ecu_coefficients=tuple(map(float, record["mander"]["eps_cu_by_coefficient"])),
    )
    return result, x, y, eu


def _verify(q, record):
    m, x, y, eu = _calculate(q, record)
    _check(
        m == record["mander"]
        and q["core_fcc_mpa"] == m["fcc_mpa"]
        and q["core_epsc0"] == -m["eps_cc"]
        and q["core_epsU"]
        == -m["eps_cu_by_coefficient"][str(record["ecu_coefficient"])],
        "confinement and signed Concrete04 inputs disagree",
    )
    return m, x, y, eu


def _writer(rows, group):
    def add(
        model,
        key,
        value,
        unit,
        basis,
        impact,
        source,
        refs,
        status="Active",
        sensitivity="Untested",
    ):
        if isinstance(value, float):
            _check(math.isfinite(value), "non-finite " + key)
        rows.append(
            {
                "id": f"F{len(rows) + 1:03}",
                "group": group,
                "model": model,
                "parameter": key,
                "value": value,
                "unit": unit,
                "status": status,
                "sensitivity": sensitivity,
                "basis": basis,
                "impact": impact,
                "source": source,
                "refs": refs.split(),
            }
        )

    return add


def _rc(rows, category, name, frames, mat, section):
    q = mat["frame_sections"][section]
    conf = category.lower() + "_core_confinement"
    d = mat[conf]["sections"][section]
    m, x, y, eu = _verify(q, d)
    _check(
        q["core_model"] == "Concrete04"
        and q["core_patch_boundary"] == "HOOP_CENTRELINE"
        and mat["frame_detailing_trial"]["sections"][section].items() <= q.items()
        and all(
            math.isclose(q[key + "_mm"], f["physical_" + key + "_m"] * 1000)
            for key in ("width", "depth")
            for f in frames
        ),
        "RC geometry, detailing or core model mismatch",
    )
    add = _writer(rows, f"RC {category.lower()} · {name}")
    src = f"{MAT} / frame_sections.{section}."
    confsrc = f"{MAT} / {conf}.sections.{section}."
    props = frames[0]["properties"]
    add(
        "forceBeamColumn",
        "Segments",
        len(frames),
        "elements",
        "Export section mapped to " + section,
        "Counts include mesh subdivisions.",
        members.MODEL + " / frames[].properties.section",
        "F07",
        DERIVED,
    )
    add(
        "Fiber",
        "Weight density",
        props["weight"],
        "kN/m³",
        "Exported property for the gravity source.",
        "Distinguish the archived section metadata from gravity loading.",
        members.MODEL + " / frames[].properties.weight",
        "F07",
        "Source",
    )
    for key, unit in (
        ("width_mm", "mm"),
        ("depth_mm", "mm"),
        ("cover_mm", "mm"),
        ("tie_diameter_mm", "mm"),
        ("bar_diameter_mm", "mm"),
        ("bars_along_y", "bars"),
        ("bars_along_z", "bars"),
        ("core_patch_boundary", "—"),
        ("cover_fibers", "divisions"),
        ("core_fibers", "divisions"),
    ):
        basis = CAGE
        impact = "Controls reinforcement location and axial–flexural capacity."
        if key in ("width_mm", "depth_mm"):
            basis = (
                "Source dimension checked against every segment in local "
                + ("y" if key == "width_mm" else "z")
                + "."
            )
            impact = "Controls section area and lever arm."
        elif key == "cover_mm":
            basis = "Clear to outside of hoop. Assumed until detailing is verified."
        elif key.endswith("_fibers"):
            basis = "Rectangular core n × n. Two side patches c × 2n and two face patches n × c use cover count c."
            impact = "Controls integration of strains and stresses."
        elif key == "core_patch_boundary":
            basis = "Patch inset equals clear cover plus half hoop diameter."
            impact = "Defines which concrete is confined."
        add(
            "Fiber",
            key,
            q[key],
            unit,
            basis,
            impact,
            src + key + " · " + DEFS,
            "F02 F14"
            if key
            in (
                "cover_mm",
                "bar_diameter_mm",
                "bars_along_y",
                "bars_along_z",
                "tie_diameter_mm",
            )
            else "F07",
        )
    for key, unit, reason in (
        (
            "bars_per_side",
            "bars",
            "Explicit local y and z counts override this fallback.",
        ),
        (
            "unit_weight_kN_m3",
            "kN/m³",
            "Section metadata only. The fiber command has no weight argument.",
        ),
        ("core_fpcu_mpa", "MPa", "Concrete04 omits a residual-strength argument."),
    ):
        add(
            "Legacy field",
            key,
            q[key],
            unit,
            reason,
            "Do not substitute for the applied input.",
            src + key + " · " + DEFS,
            "F04",
            "Inactive",
        )
    for key in ("section_tag", "cover_tag", "core_tag", "rebar_tag"):
        add(
            "Fiber",
            key,
            q[key],
            "tag",
            "Assignment identifier.",
            "Resolves material to section.",
            src + key,
            "F07",
        )
    area = math.pi * q["bar_diameter_mm"] ** 2 / 4
    for key, value, unit, basis in (
        (
            "Bar centre inset",
            q["cover_mm"] + q["tie_diameter_mm"] + q["bar_diameter_mm"] / 2,
            "mm",
            "Cover + tie diameter + half bar diameter.",
        ),
        (
            "As",
            area * m["bar_count"],
            "mm²",
            "Perimeter count × π db²/4. Steel fibers overlay concrete.",
        ),
        (
            "As / Ag",
            area * m["bar_count"] / (q["width_mm"] * q["depth_mm"]),
            "ratio",
            "Longitudinal area divided by gross rectangle.",
        ),
    ):
        add(
            "Fiber",
            key,
            value,
            unit,
            basis,
            "Affects the steel contribution to stiffness and strength.",
            src + "bar_diameter_mm · " + DEFS,
            "F07 F14",
            DERIVED,
        )
    for key, unit in (
        ("cover_fc_mpa", "MPa"),
        ("cover_epsc0", "strain"),
        ("cover_fcu_mpa", "MPa"),
        ("cover_epsU", "strain"),
    ):
        add(
            "Concrete01",
            key,
            -abs(q[key]),
            unit,
            "Primer cover example converted from ksi. Compression shown negative. No tension.",
            "Defines cracking idealization, peak and post-peak loss.",
            src + key + " · " + DEFS,
            "F01 F02",
            "Active · example",
        )
    ec = 2 * q["cover_fc_mpa"] / abs(q["cover_epsc0"])
    _check(math.isclose(ec, q["core_Ec_mpa"]), "core Ec differs from cover tangent")
    add(
        "Concrete01",
        "Initial tangent",
        ec,
        "MPa",
        "2 × fpc / εc0.",
        "Sets uncracked compression stiffness.",
        DEFS,
        "F02",
        DERIVED,
    )
    for key, unit, reason in (
        (
            "core_fcc_mpa",
            "MPa",
            "Mander equal-pressure equation with the weaker effective pressure.",
        ),
        ("core_epsc0", "strain", "−|εco| [1 + 5 (fcc / fco − 1)]."),
        (
            "core_epsU",
            "strain",
            "Negative of the adopted strain limit. Compression drops out beyond this point.",
        ),
        ("core_Ec_mpa", "MPa", "Matched to the Concrete01 cover tangent."),
    ):
        add(
            "Concrete04",
            key,
            -q[key] if key == "core_fcc_mpa" else q[key],
            unit,
            reason + " No tension branch supplied.",
            "Controls core stiffness, capacity and post-peak response.",
            src + key + " · " + DEFS,
            "F03 F04 F06" if key == "core_epsU" else "F03 F04",
            DERIVED,
        )
    for key in (
        "fy_rebar_mpa",
        "E0_mpa",
        "steel_b",
        "steel_R0",
        "steel_cR1",
        "steel_cR2",
    ):
        reason = {
            "fy_rebar_mpa": "Nominal Fe500 trial steel.",
            "E0_mpa": "Assumed reinforcing steel modulus.",
            "steel_b": "Assumed hardening modulus divided by initial modulus.",
        }.get(key, "Documented transition family adopted in the material card.")
        add(
            "Steel02",
            key,
            q[key],
            "MPa" if key.endswith("mpa") else "—",
            reason + " No coupon fit.",
            "Controls yielding, hardening and reversal curvature.",
            src + key + " · " + DEFS,
            "F08",
            "Active · assumed",
        )
    add(
        "Steel02",
        "a1, a2, a3, a4, sigInit",
        "0, 1, 0, 1, 0",
        "ratios, MPa",
        "Optional arguments omitted. Documentation defaults.",
        "No added isotropic hardening or initial stress.",
        DEFS,
        "F08",
        "Default",
    )
    nu = q.get("poisson_ratio", 0.20)
    et = 5000 * math.sqrt(q["cover_fc_mpa"])
    gt = et / (2 * (1 + nu))
    j = rectangular_torsion_J(q["width_mm"], q["depth_mm"])
    for key, value, unit, basis in (
        ("ν", nu, "ratio", "Isotropic Poisson assumption."),
        (
            "E for torsion",
            et,
            "MPa",
            "5000 √fc using cover strength as a proxy. Cube-grade equivalence unverified.",
        ),
        ("G", gt, "MPa", "E for torsion / [2 (1 + ν)]."),
        ("J", j, "mm⁴", "Gross rectangular Saint-Venant approximation."),
        ("GJ", gt * j * 1e-9, "kN m²", "Elastic torsional rigidity passed to Fiber."),
    ):
        add(
            "Fiber torsion",
            key,
            value,
            unit,
            basis,
            "Elastic torsion remains after flexural cracking.",
            DEFS,
            "F15",
            "Active · assumed" if key == "ν" else DERIVED,
            "Proposed · cracked torsion study",
        )
    _confinement(add, confsrc, d, m, x, y, eu)


def _confinement(add, src, d, m, x, y, eu):
    law = "Rectangular confinement"
    for key, value, unit in (
        ("hoop_spacing_mm", d["detailing"]["hoop_spacing_mm"], "mm"),
        ("legs_x", x, "legs"),
        ("legs_y", y, "legs"),
    ):
        add(
            law,
            key,
            value,
            unit,
            TIE + " x and y denote the two section directions.",
            "Controls transverse steel ratio and pressure.",
            src + "detailing",
            "F03 F14",
            "Active · assumed",
        )
    if "max_leg_spacing_mm" in d["detailing"]:
        add(
            law,
            "max_leg_spacing_mm",
            d["detailing"]["max_leg_spacing_mm"],
            "mm",
            TIE,
            "Controls unsupported cage width.",
            src + "detailing",
            "F14",
            DERIVED,
        )
    add(
        law,
        "fyh",
        d["assumed_hoop_yield_mpa"],
        "MPa",
        "Assumed equal to nominal longitudinal yield.",
        "Scales confinement pressure.",
        src + "assumed_hoop_yield_mpa",
        "F03",
        "Active · assumed",
    )
    add(
        law,
        "εsu",
        eu,
        "strain",
        "Hoop strain assumed from a wall study. Column default verified indirectly by recalculation.",
        "Scales strain limit linearly above 0.004.",
        src + "mander · components/sections/column_confinement_option.py:77–100",
        "F05",
        "Active · assumed",
        "Proposed · "
        + ", ".join(map(str, ASSUMPTIONS["hoop_ultimate_strain_sensitivity"])),
    )
    add(
        law,
        "Ultimate strain coefficient",
        d["ecu_coefficient"],
        "—",
        "Project adaptation of a wall assessment expression. No explicit 0.05 cap.",
        "|εcu| = 0.004 + coefficient × (ρx + ρy) fyh εsu / fcc.",
        src + "ecu_coefficient",
        "F05 F06",
        "Active · assumed",
        "Alternative 1.4 from energy estimate",
    )
    for key, value in m.items():
        if key == "eps_cu_by_coefficient":
            for k, strain in value.items():
                if float(k) != d["ecu_coefficient"]:
                    add(
                        law,
                        "|εcu| at coefficient " + k,
                        strain,
                        "strain",
                        "Archive calculation for alternative coefficient.",
                        "Changes crushing cutoff.",
                        src + "mander." + key,
                        "F05",
                        TEST,
                        "Calculated only",
                    )
            continue
        unit = (
            "mm"
            if key.endswith("_mm")
            else "MPa"
            if key.endswith("_mpa")
            else "bars"
            if key == "bar_count"
            else "strain"
            if key == "eps_cc"
            else "ratio"
        )
        add(
            law,
            key,
            value,
            unit,
            "Recomputed from hoop centreline, clear gaps, engaged bars and ties. Uses the smaller transverse pressure.",
            "Determines core strength and peak strain. Values here are magnitudes.",
            src
            + "mander."
            + key
            + " · components/sections/mander_confinement.py:64–239",
            "F03",
            DERIVED,
        )


def _steel(rows, frames, config, mat, devices):
    add = _writer(rows, "Steel braces")
    a = mat["brace_steel"]
    p = frames[0]["properties"]
    src = MAT + " / brace_steel."
    replaced = {x["source_frame"] for x in devices["links"]}
    active = [f for f in frames if f["object"] not in replaced]
    _check(
        len(frames) == len({f["object"] for f in frames}) == 112
        and len(active) == 72
        and a["E_mpa_override"] is None
        and math.isclose(a["fy_mpa"] * 1000, a["fy_kN_m2"]),
        "steel count or properties",
    )
    proxy = math.fsum(
        f["length"] * p["A"] * p["weight"] for f in frames if f["object"] in replaced
    )
    _writer(rows, "Device connections")(
        "Weight proxy",
        "Replaced SHS weight",
        proxy,
        "kN",
        "Source length × area × weight density, summed over removed hosts. Separate load-ledger check in m6_mass_inventory.",
        "Replace the proxy once actual hardware and extender weights are available.",
        members.MODEL + " / frames · tools/kobe_recovery/m6_mass_inventory.py:107–137",
        "F10 F16",
        "Source · derived",
        "Proposed · reconcile gravity and mass",
    )
    roles = Counter(config["display_member_roles"][f["object"]] for f in active)
    add(
        "corotTruss",
        "Retained",
        len(active),
        "elements",
        "Source SHS count less one host per FVD. "
        + ", ".join(f"{k} {n}" for k, n in sorted(roles.items()))
        + ".",
        "Only retained steel paths carry independent truss force.",
        CONFIG + " / display_member_roles · " + DEVICE + " / links",
        "F10",
        DERIVED,
    )
    for key, value, unit, basis in (
        ("Section", p["section"], "—", "Source SHS designation. Both ends released."),
        ("A", p["A"] * 1e6, "mm²", "Exported area includes source shape conventions."),
        ("E0", p["E"] / 1000, "MPa", "Exported modulus. No material override."),
        (
            "Weight density",
            p["weight"],
            "kN/m³",
            "Source gravity property. Device hardware weight needs confirmation.",
        ),
    ):
        add(
            "Steel01 / corotTruss",
            key,
            value,
            unit,
            basis,
            "Axial steel path only. No bending or local buckling.",
            members.MODEL + " / frames[].properties · " + BUILD,
            "F09 F10",
            "Source" if key == "Weight density" else "Active",
        )
    add(
        "Steel01",
        "fy",
        a["fy_mpa"],
        "MPa",
        "Nominal Fe345 designation from assignment audit. No mill test or exported yield value.",
        "Sets axial yield.",
        src + "fy_mpa · parameter_references.brace.fy_mpa",
        "F09",
        "Active · assumed",
        "Proposed · 310, 355, 379.5 MPa",
    )
    add(
        "Steel01",
        "b",
        a["hardening_ratio"],
        "ratio",
        "Analyst choice. No SHS coupon fit. Isotropic options omitted.",
        "Post-yield tangent ratio.",
        src + "hardening_ratio · parameter_references.brace.b",
        "F09",
        "Active · assumed",
        "Proposed · 0.003, 0.02",
    )
    add(
        "Steel01",
        "Nominal axial yield",
        a["fy_kN_m2"] * p["A"],
        "kN",
        "A × fy in the axial material.",
        "Compression buckling and fracture limits remain unknown.",
        src + "fy_kN_m2 · " + BUILD,
        "F09 F10",
        DERIVED,
    )
    add(
        "corotTruss",
        "Gusset, imperfection and fracture",
        "Unresolved",
        "—",
        "No separate gusset stiffness, buckling or fracture card.",
        "Compression capacity and cyclic deterioration require separate checks.",
        BUILD,
        "F10",
        MISSING,
        "Proposed · explicit brace and joint model",
    )


def _series(ea, kd, length, k):
    _check(
        ea > 0
        and kd > 0
        and length >= 0
        and math.isclose(k, 1 / (1 / kd + length / ea)),
        "series compliance mismatch",
    )


def _devices(rows, direct, a):
    folder = direct.parents[1] / "SharedPair/Sizing"
    p = _read(folder / "Plan.json")
    b = _read(folder / "Basis.json")
    comparison = _read(folder / "Comparison.json")
    screen = selected(folder, p, _sha)
    e = check_extender(folder, p, screen)
    _check(
        p["links"] == a["links"]
        and p["workbook_sha256"] == a["workbook_sha256"]
        and p["model_sha256"] == a["model_sha256"]
        and screen["groups"]
        == a["selected"]
        == comparison["cases"]["Selected"]["groups"]
        and p["bound"] == "nominal"
        and b["header_attachment"] == "SHARED_NODES"
        and b["removed_hosts"] == 40
        and b["artifacts"]["Plan.json"] == _sha(folder / "Plan.json")
        and comparison["basis"] == _sha(folder / "Basis.json")
        and all(
            p["connectivity_sha256"] == _sha(direct / axis / members.CONNECTIVITY)
            for axis in ("XY", "YX")
        ),
        "Direct device plan or sizing basis mismatch",
    )
    for g in "CDEF":
        q = a["selected"][g]
        base = p["groups"][g]
        values = base["inputs"]
        links = [r for r in a["links"] if r["group"] == g]
        ((axis, level),) = {(r["axis"], r["level"]) for r in links}
        _check(
            len(links) == q["count"] == base["total_units"]
            and (q["Cd"], q["alpha"], q["K"]) == (5471, 0.4, screen["groups"]["C"]["K"])
            and base["units"] == 1
            and base["model"] == 20870
            and all(math.isclose(r["chord_mm"], e["trial_mm"]) for r in links)
            and all(
                math.isclose(values["Sizing!" + g + str(row)], v)
                for row, v in ((50, e["trial_mm"]), (11, 1.15), (52, 0.85))
            )
            and math.isclose(
                values["Sizing!" + g + "48"] * values["Sizing!" + g + "49"], e["ea"]
            ),
            "link count or stiffness inputs",
        )
        _series(e["ea"], e["k_device"], e["trial_mm"], q["K"])
        add = _writer(rows, f"FVD {g} · {axis} L{level}")
        src = f"{DEVICE} / selected.{g}."
        impact = "Controls force transfer, phase and energy dissipation."
        add(
            "twoNodeLink",
            "count",
            len(links),
            "links",
            f"{sum(r['bay'] != r['workbook_bay'] for r in links)} bays differ from workbook. Native endpoints govern.",
            "One axial replacement per source diagonal.",
            DEVICE + " / links[].group, bay, workbook_bay",
            "F11",
        )
        for key, unit, basis in (
            (
                "Cd",
                "kN (s/m)^α",
                "Selected nominal coefficient in F = Cd |v|^α sign(v), using piston speed.",
            ),
            (
                "alpha",
                "—",
                "Workbook exponent retained. No project force–velocity fit.",
            ),
            ("K", "kN/m", "Series stiffness 1 / (1 / Kdevice + L / EA)."),
        ):
            add(
                "ViscousDamper",
                key,
                q[key],
                unit,
                basis,
                impact,
                src
                + key
                + " · "
                + SIZING
                + "Selected/Sizing.json · tools/kobe_recovery/history.py:300–305",
                "F12 F13",
                DERIVED if key == "K" else "Active",
                MODAL + " · ±15%"
                if key == "Cd"
                else MODAL + " · extender lengths"
                if key == "K"
                else "Untested",
            )
        if base["Cd"] != q["Cd"]:
            prior = comparison["cases"]["Baseline"]["groups"][g]
            _check(
                prior["Cd"] == base["Cd"]
                and not prior["within_limits"]
                and prior["screen_force_kN"] > q["force_limit_kN"],
                "baseline screening discrepancy",
            )
            add(
                "Maxwell screen",
                "Prior Cd",
                base["Cd"],
                "kN (s/m)^α",
                f"Baseline force screen {prior['screen_force_kN']:.3f} kN exceeded the force target.",
                "Explains coefficient change.",
                SIZING + "Comparison.json / cases.Baseline.groups." + g,
                "F13",
                TEST,
                MODAL,
            )
        for key, unit, basis in (
            ("force_limit_kN", "kN", "Workbook target for a single unit."),
            ("travel_limit_mm", "mm", "One-sided stroke target."),
            ("screen_force_kN", "kN", "max(observed peak, 1.15 Cd vmax^α)."),
            ("screen_travel_mm", "mm", "Peak absolute piston stroke + allowance."),
        ):
            add(
                "Maxwell screen",
                key,
                q[key],
                unit,
                basis,
                "Reduced-model sizing only. Direct response requires a separate check.",
                src + key + " · tools/kobe_recovery/m6_checks.py:35–50",
                "F12 F16",
                "Target" if "limit" in key else TEST,
                MODAL,
            )
    add = _writer(rows, "Device connections")
    for key, unit, label in (
        ("model", "catalogue ID", "Workbook reference only."),
        ("units", "per host", "One device per link."),
        ("allowance_mm", "mm", "Added to demand, leaving rated stroke unchanged."),
        ("extender", "—", "Flexible extension assumption."),
        ("pin_length_mm", "mm", "Rounded workbook length. Native chord governs."),
    ):
        (v,) = {x[key] for x in p["groups"].values()}
        add(
            "Sizing",
            key,
            v,
            unit,
            label,
            "Hardware identification and travel check.",
            PLAN + " / groups.*." + key,
            "F16",
            "Screen input",
            MODAL,
        )
    for row, key, unit in (
        (48, "Extender E", "MPa"),
        (49, "Extender A", "mm²"),
        (50, "Flexible length", "mm"),
        (11, "Upper Cd factor", "ratio"),
        (52, "Lower Cd factor", "ratio"),
    ):
        (v,) = {p["groups"][g]["inputs"][f"Sizing!{g}{row}"] for g in "CDEF"}
        is_scale = row in (11, 52)
        add(
            "Series spring" if not is_scale else "Maxwell screen",
            key,
            v,
            unit,
            "Workbook factor applied to nominal Cd."
            if is_scale
            else "Workbook HSS proxy. Full chord assumed flexible.",
            "Changes force, phase and piston travel.",
            PLAN + f" / Sizing!C{row}:F{row}",
            "F12 F13",
            TEST if is_scale else "Active · assumed",
            MODAL,
        )
    for key, unit, basis in (
        ("ea", "N", "E × A for assumed HSS."),
        (
            "k_device",
            "kN/m",
            "Workbook Catalog!H13. Independent stiffness test unavailable.",
        ),
        ("cb_mm", "mm", "Workbook Catalog!I13. Clearance trial only."),
    ):
        add(
            "Series spring",
            key,
            e[key],
            unit,
            basis,
            "Affects effective compliance and free extension length.",
            EXT + " / " + key + " · tools/kobe_recovery/m6_extender.py:84–115",
            "F13 F16",
            TEST if key == "cb_mm" else "Active · assumed",
            MODAL,
        )
    for case in e["cases"]:
        add(
            "Series spring",
            case["label"] + " K",
            case["K"],
            "kN/m",
            f"Flexible length {case['length_mm']:.4f} mm.",
            "Sensitivity of the series compliance.",
            EXT + " / cases[].K",
            "F13",
            TEST,
            MODAL,
        )
    source = "components/sections/devices.py:23–40,69–90"
    add(
        "twoNodeLink",
        "Local DOF",
        1,
        "axis",
        "Pin-to-pin axial link replaces host at its two native endpoints. No additional parallel truss.",
        "No transverse spring, end moment or link P-Delta option.",
        "components/nonlinear_time_history/taylor_native_research.py:101–118 · "
        + source,
        "F11",
    )
    add(
        "ViscousDamper",
        "LGap",
        0,
        "m",
        "No initial slack in the command.",
        "Immediate engagement.",
        source,
        "F12",
        "Active · assumed",
        "Proposed · measured free play",
    )
    for key, val in (("NM", 1), ("RelTol", 1e-6), ("AbsTol", 1e-10), ("MaxHalf", 15)):
        add(
            "ViscousDamper",
            key,
            val,
            "—",
            "Optional integration arguments omitted. Documented DP54 defaults, runtime internals unqueried.",
            "Local update and subdivision, independent of global Newton limits.",
            source,
            "F12 F13",
            "Default",
        )
    add(
        "Native damping",
        "Rayleigh exclusion",
        "TwoNodeLink, CorotTruss",
        "—",
        "Verified against damping element counts.",
        "Excludes these elements from the stiffness term. Nodal mass damping remains separate.",
        ASSEMBLY + " / damping.excluded_element_types",
        "F10 F11",
    )
    add(
        "Connection",
        "Pin and joint data",
        "Unresolved",
        "—",
        "Pin stiffness, offsets, gusset slip, anchorage capacity and hardware masses need project evidence.",
        "Joint flexibility may change effective K and local forces.",
        source,
        "F11 F16",
        MISSING,
        "Proposed · component and assembly tests",
    )


def catalog(direct: Path) -> tuple[list[dict], list[dict]]:
    """Resolve the two Direct assignments and reproduce the supporting parameter calculations."""
    direct = Path(direct).resolve()
    groups, cfg, m, devices = _pair(direct)
    rows = []
    add = _writer(rows, "RC frame")
    for key, v, unit, basis in (
        (
            "Transformation",
            "PDelta",
            "—",
            "Geometric stiffness in the frame transformation.",
        ),
        ("Lobatto stations", 5, "points", "Includes both ends of each mesh segment."),
        ("Local iteration cap", 30, "iterations", "Element state determination."),
        ("Local tolerance", 1e-10, "work", "Element compatibility test."),
    ):
        add(
            "forceBeamColumn",
            key,
            v,
            unit,
            basis,
            "Affects distributed response and element convergence.",
            BUILD,
            "F07",
            "Active · code",
        )
    add(
        "Trial layout",
        "Drawing and joint verification",
        "Unresolved",
        "—",
        CAGE,
        "Anchorage, capacity shear and interaction checks remain open.",
        DEMAND + " / frame_detailing_trial.source",
        "F14",
        MISSING,
    )
    _check(
        {cfg["frame_section_mapping"][n] for c, n in groups if c != "BRACE"}
        == set(m["frame_sections"]),
        "unmapped section",
    )
    for (category, name), frames in sorted(groups.items()):
        if category == "BRACE":
            _steel(rows, frames, cfg, m, devices)
        else:
            _rc(rows, category, name, frames, m, cfg["frame_section_mapping"][name])
    _devices(rows, direct, devices)
    return rows, _references()


def _references():
    refs = []

    def ref(authors, year, title, venue, url, locator, use, doi="—"):
        refs.append(
            {
                "id": f"F{len(refs) + 1:02}",
                "authors": authors,
                "year": year,
                "title": title,
                "venue": venue,
                "doi": doi,
                "url": url,
                "locator": locator,
                "use": use,
            }
        )

    def ops(name, page, section, use):
        ref(
            "OpenSeesPy project",
            "n.d.",
            name,
            "OpenSeesPy 3.5.1.3 documentation",
            "https://openseespydoc.readthedocs.io/en/latest/src/" + page + ".html",
            "§" + section + " command arguments",
            use,
        )

    ref(
        "F. McKenna and M. Scott",
        "2001",
        "The OpenSees Examples Primer, version 1.0",
        "PEER, UC Berkeley",
        "https://opensees.berkeley.edu/OpenSees/OpenSeesExamples1.1.pdf#page=9",
        "Example 2.1, PDF p. 9, Concrete01 tag 2",
        "Cover reference −5 ksi, −0.002, 0, −0.006. Illustrative values only.",
    )
    ops(
        "Concrete01",
        "Concrete01",
        "4.14.2.1",
        "Signs, initial slope and zero tensile strength.",
    )
    ref(
        "J. B. Mander, M. J. N. Priestley and R. Park",
        "1988",
        "Theoretical Stress-Strain Model for Confined Concrete",
        "Journal of Structural Engineering 114(8), 1804–1826",
        "https://doi.org/10.1061/%28ASCE%290733-9445%281988%29114%3A8%281804%29",
        "Eqs. 5, 22–24 and 29",
        "Peak strain and confinement. The project applies the equal-pressure formula to the smaller pressure.",
        "10.1061/(ASCE)0733-9445(1988)114:8(1804)",
    )
    ops(
        "Concrete04",
        "Concrete04",
        "4.14.2.4",
        "Independent Ec, compression envelope and optional tension arguments.",
    )
    ref(
        "A. Niroomandi, S. Pampanin, R. P. Dhakal and M. Soleymani Ashtiani",
        "2016",
        "Finite element analysis of RC rectangular shear walls under bi-directional loading",
        "NZSEE Annual Conference, O-48",
        "https://www.nzsee.org.nz/db/2016/Papers/O-48%20Niroomandi.pdf",
        "Eq. 2 and discussion before Tables 2–3",
        "Wall study with 1.4 coefficient and 0.06 steel strain. No direct beam or column calibration.",
    )
    ref(
        "A. V. Shegay, R. S. Henry, K. J. Elwood and C. J. Motter",
        "2019",
        "Deformation limits for design and assessment of RC walls",
        "Pacific Conference on Earthquake Engineering, Auckland",
        "https://db.nzsee.org.nz/2019/Oral/11A.03%20Shegay.pdf#page=4",
        "Table 1, New Zealand assessment limit",
        "Wall assessment coefficient 0.6 with cap 0.05. Transfer to frames is a study assumption.",
    )
    ops(
        "forceBeamColumn",
        "ForceBeamColumn",
        "4.2.3.6",
        "Transformation, integration and compatibility controls. Values come from project code.",
    )
    ref(
        "OpenSees project",
        "n.d.",
        "Steel02 Material",
        "OpenSees documentation",
        "https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/Steel02.html",
        "§3.1.8.2, parameter table and Fig. 3.1.8.8",
        "Transition and optional hardening controls. No Fe500 coupon verification.",
    )
    ops(
        "Steel01",
        "steel01",
        "4.14.1.1",
        "Yield, modulus, kinematic hardening and optional isotropic hardening.",
    )
    ops(
        "Corotational Truss Element",
        "corotTruss",
        "4.2.2.2",
        "Axial area, uniaxial material and damping option.",
    )
    ops(
        "Two Node Link Element",
        "twoNodeLink",
        "4.2.5.1",
        "Local direction, P-Delta and damping options.",
    )
    ops(
        "ViscousDamper Material",
        "ViscousDamper",
        "4.14.5.4",
        "Maxwell series parameters and documented integration defaults. No product qualification.",
    )
    ref(
        "S. Akcelyan, D. G. Lignos and T. Hikino",
        "2018",
        "Adaptive numerical method algorithms for nonlinear viscous and bilinear oil damper models subjected to dynamic loading",
        "Soil Dynamics and Earthquake Engineering 113, 488–502",
        "https://infoscience.epfl.ch/entities/publication/2cb14813-1d52-42a2-8338-9aef52a236c4",
        "Abstract, pp. 488–502",
        "Axial stiffness and adaptive integration. M6 numerical values come from the archive.",
        "10.1016/j.soildyn.2018.06.021",
    )
    ref(
        "Government of Nepal",
        "2025",
        "NBC 105, Seismic Design of Buildings in Nepal",
        "Nepal National Building Code",
        "https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf",
        "Annex A §§4.1.2–4.1.3, 4.2.2–4.2.3, 4.3 and 4.4, pp. 61–73. Beam Figs. 4-2, 4-4, column Figs. 4-6, 4-8, joint Figs. 4-10 to 4-12.",
        "Frame detailing references checked against the published clauses. Verify the applicable edition, joint shear, anchorage and actual drawings.",
    )
    ref(
        "Bureau of Indian Standards",
        "2000",
        "IS 456, Plain and Reinforced Concrete — Code of Practice",
        "BIS",
        "",
        "§6.2.3.1 as cited in definitions.py",
        "Indirect citation for the elastic modulus expression only. Strength basis requires review.",
    )
    ref(
        "Taylor Devices",
        "n.d.",
        "Fluid viscous dampers, metric dimensions",
        "Manufacturer dimensional sheet",
        "https://www.taylordevices.com/custom/pdf/brochures/Taylor%20Devices%20FVD%20Dimensions_Metric.pdf#page=1",
        "p. 1, row 20870 as cited by M6_DAMPER_BRACE_REVIEW.md",
        "Indirect citation. Manufacturer PDF was unavailable for independent checking. Confirm dimensions, stiffness, rating and certified tests.",
    )
    return refs
