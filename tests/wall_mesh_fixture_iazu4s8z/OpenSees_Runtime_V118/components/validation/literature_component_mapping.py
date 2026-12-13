"""Map checked literature inputs to OpenSeesPy component reference cases.

[REF L006 L011 L012 L108 L109 L110 L111 L112 L113]
[REF docs/source/components/validation/literature_component_mapping.py.md]
The runner owns its native domain. It does not accept a building model or
activate project material and device assignments.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from time import perf_counter

from components.sections import verified_source_values as values
from components.sections.literature_parameter_sets import (
    guerrero2025_brb_steel02,
    ozkaya2026_device,
)


def _partial(prefix, source, specimen, targets, open_inputs, native_fields=None):
    known = {}
    prefix += "."
    for key in values.keys(prefix):
        field = key.removeprefix(prefix)
        record = values.get(key)
        unit = "kN/m2" if record.unit == "MPa" else record.unit
        known[field] = dict(value=values.value(key, unit), unit=unit, source=record.source,
                            locator=record.locator, register_key=key)
    native_inputs = {
        material: {arg: sign * known[field]["value"] for arg, (field, sign) in fields.items()}
        for material, fields in (native_fields or {}).items()
    }
    return dict(specimen=specimen, source=source, status="PARTIAL_REFERENCE_INPUTS",
                targets=targets, known=known, native_inputs=native_inputs, open_inputs=open_inputs)


def component_mappings(*, brb_story=1):
    """Return independent reference mappings in kN–m–s units.

    The BRB story selector addresses the paper's 15-storey numerical frame.
    The `known` fields include the printed source locators. Missing material
    arguments are recorded separately and cannot construct a native law.
    [REF docs/source/components/validation/literature_component_mapping.py.md]
    """
    if type(brb_story) is not int or not 1 <= brb_story <= 15:
        raise ValueError("L012 numerical-frame storey must be an integer from 1 to 15")
    fvd = ozkaya2026_device()
    brb = guerrero2025_brb_steel02()
    area_group = ("stories_1_5", "stories_6_10", "stories_11_15")[(brb_story - 1) // 5]
    steel = dict(brb["steel02"])
    for key in ("Fy", "E0"):
        steel[key] = values.convert(steel[key], "MPa", "kN/m2")
    wall = values.peer_b3_wall_cards()
    for region, fields in (("web_concrete", ("fpcc", "Ec", "ft")),
                           ("confined_concrete", ("fpcc", "Ec", "ft")),
                           ("steel_web", ("fyp", "fyn", "E0")),
                           ("steel_boundary", ("fyp", "fyn", "E0"))):
        for key in fields:
            wall[region][key] = values.convert(wall[region][key], "MPa", "kN/m2")

    return {
        "beam": _partial("marder2018.cyc", "L113", "CYC",
            {"Fiber": "rectangular section with separate top and bottom bar layers",
             "Concrete01": "fpc = -fc and epsc0 = -peak-strain magnitude",
             "Steel02": "Fy = longitudinal coupon-batch mean",
             "confinement_layout": "separate hinge and outer stirrup zones"},
            {"Concrete01": "fit post-peak and residual terms to the published cylinder curves; confined response",
             "Steel02": "elastic modulus and fitted cyclic parameters; stirrup yield not reported",
             "protocol": "digital CYC force–displacement history for checking the fitted law"},
            {"Concrete01.cover": {"fpc": ("fc", -1), "epsc0": ("concrete_peak_strain_magnitude", -1)},
             "Steel02.longitudinal": {"Fy": ("longitudinal_fy", 1)}}),
        "column": _partial("rodrigues2016.pc01_n19", "L108", "PC01-N19",
            {"Fiber": "300 × 500 mm section with unequal bar counts by face and two hoop zones",
             "Concrete01": "fpc = -fcm for the unconfined cover",
             "Steel02": "Fy = fy, E0 = Es for the reported reinforcing steel"},
            {"Fiber": "dimensioned cover/bar centers and separate hoop steel properties",
             "Concrete01": "peak strain, post-peak response and confined envelope",
             "Steel02": "cyclic shape and hardening fit",
             "protocol": "raw synchronized lateral and axial loading histories"},
            {"Concrete01.cover": {"fpc": ("fcm", -1)},
             "Steel02.rebar": {"Fy": ("fy", 1), "E0": ("Es", 1)}}),
        "brace": _partial("salawdeh2013.g2", "L109", "G2",
            {"forceBeamColumn": "two unstiffened Lobatto elements plus separate stiffened end elements",
             "Corotational": "checked fixed-end test basis and initial member camber",
             "Steel02": "paper reports a G2 yield strength, with incomplete cyclic law",
             "Fatigue": "E0 and m for the individual fibers"},
            {"Steel02": "G2 elastic modulus and complete cyclic coefficients",
             "Fiber": "G2 end stiffener section dimensions and constitutive properties",
             "protocol": "original G2 loading history and identification of its actuator targets"},
            {"Steel02.g2": {"Fy": ("fy", 1)},
             "Fatigue.g2_fiber": {"E0": ("fatigue_E0", 1), "m": ("fatigue_m", 1)}}),
        "wall_boundary": _partial("shegay2018.c10", "L111", "C10",
            {"E_SFI_MVLEM_3D": "solid-panel geometry with distinct web and confined ends",
             "ConcreteCM": "fpcc = -fc and epcc = concrete_peak_strain for unconfined concrete",
             "SteelMPF": "coupon yields by bar function, retained independently"},
            {"FSAM": "specimen-calibrated friction, dowel response and exact confined length",
             "ConcreteCM": "confined and unconfined envelopes, transition and tension terms",
             "SteelMPF": "modulus and cyclic parameters"},
            {"ConcreteCM.web": {"fpcc": ("fc", -1), "epcc": ("concrete_peak_strain", 1)}}),
        "wall_opening": _partial("massone2019.mr2", "L110", "MR2",
            {"geometry": "centered base opening with separate jamb and end reinforcing",
             "ConcreteCM": "fpcc = -fc for unconfined concrete",
             "SteelMPF": "web, jamb and exterior coupon yields",
             "SAFE_reference": "published smeared reinforcement ratios, specific to the SAFE model"},
            {"FSAM": "mapped zone extents and independently fitted FSAM friction and dowel inputs",
             "ConcreteCM": "confined and unconfined envelopes, transition and tension terms",
             "SteelMPF": "modulus and cyclic parameters"},
            {"ConcreteCM.web": {"fpcc": ("fc", -1)}}),
        "coupling_beam": dict(specimen=None, source="L112", status="SOURCE_EXCERPT",
            open_inputs={"specimen_data": "Naish et al. Part I full paper and Part II pp. 1068–1076"}),
        "wall_material_reference": dict(specimen="RW-A15-P10-S78", source="L006",
            locator="Appendix B.3, printed pp. 90–91, web and confined boundary material listings",
            status="NATIVE_MATERIAL_REFERENCE", parameters=wall),
        "fvd": dict(specimen="Taylor 17170 with extender", source="L011",
            locator="Sec. 2.2, Table 6, PDF p. 12",
            status="NATIVE_MATERIAL_REFERENCE",
            parameters=dict(K=fvd["Keff"], Cd=fvd["C_si"], alpha=fvd["alpha"]),
            open_inputs={"project": "reviewed placement, installed series stiffness, rated stroke and connections"}),
        "brb": dict(specimen="15-storey numerical frame", source="L012",
            locator="Tables 4–5, PDF pp. 4–5; core area and Steel02 card",
            status="NATIVE_CORE_REFERENCE", paper_storey=brb_story,
            parameters=dict(steel02=steel, core_area_m2=brb["numerical_brb_area_m2"][area_group]),
            open_inputs={"yielding_length": "unspecified in the numerical frame",
                         "project": "reviewed placement, core, yielding segment, connections and cyclic test data"}),
    }


def _check_wall_materials(ops, card):
    from components.nonlinear_time_history.wall_boundary_mapping import (
        BOUNDARY_TAG,
        define_peer_boundary,
    )
    from components.validation.parameter_studies import CM, MPF

    ops.wipe()
    try:
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        steel = card["steel_web"]
        concrete = card["web_concrete"]
        ops.uniaxialMaterial("SteelMPF", 1, *(steel[k] for k in MPF))
        ops.uniaxialMaterial("ConcreteCM", 2, *(concrete[k] for k in CM), "-GapClose", 0)
        ops.nDMaterial("FSAM", 3, 0.0, 1, 1, 2, card["rho"]["rouXw"], card["rho"]["rouYw"],
                       card["fsam"]["nu"], card["fsam"]["alpha"])
        define_peer_boundary(ops, 1)
        return dict(status="NATIVE_FSAM_MATERIALS_CREATED", web_fsam_tag=3, boundary_fsam_tag=BOUNDARY_TAG)
    finally:
        ops.wipe()


def _check_brb(ops, parameters):
    from components.sections.devices import add_brb_corot_truss, define_brb_core_material
    from components.validation.visual_materials import ramp

    steel, area = parameters["steel02"], parameters["core_area_m2"]
    yield_strain = steel["Fy"] / steel["E0"]
    # A unit-length coupon maps imposed displacement numerically to strain.
    # This numerical normalization does not represent the paper's yielding length.
    ops.wipe()
    try:
        ops.model("basic", "-ndm", 2, "-ndf", 2)
        ops.node(1, 0, 0)
        ops.node(2, 1, 0)
        ops.fix(1, 1, 1)
        ops.fix(2, 0, 1)
        define_brb_core_material(ops, material_tag=1, **steel)
        add_brb_corot_truss(ops, element_tag=1, i_node=1, j_node=2, material_tag=1, core_area=area)
        ops.timeSeries("Linear", 1)
        ops.pattern("Plain", 1, 1)
        ops.load(2, 1, 0)
        ops.constraints("Plain")
        ops.numberer("RCM")
        ops.system("BandGeneral")
        ops.test("NormDispIncr", 1e-10, 25)
        ops.algorithm("Newton")
        ops.integrator("LoadControl", 0)
        ops.analysis("Static")
        rows = [dict(step=0, strain=0.0, force_kN=0.0)]
        for i, target in enumerate(ramp([2 * yield_strain, -2 * yield_strain, 0], 40)[1:], 1):
            ops.integrator("DisplacementControl", 2, 1, target - ops.nodeDisp(2, 1))
            if ops.analyze(1):
                raise RuntimeError(f"BRB reference coupon failed at step {i}")
            strain = ops.nodeDisp(2, 1)
            force, = ops.eleResponse(1, "axialForce")
            if not math.isclose(strain, target, abs_tol=1e-12) or not math.isfinite(force):
                raise RuntimeError(f"Invalid BRB reference coupon response at step {i}")
            rows.append(dict(step=i, strain=strain, force_kN=force))
        return rows
    finally:
        ops.wipe()


def run_mapping(out, *, brb_story=1, native=False):
    """Write the mappings and run the complete reference-card checks if selected.

    Writes to a fresh directory. The native checks use independent domains and
    synthetic loading. [REF docs/source/components/validation/literature_component_mapping.py.md]
    """
    cards = component_mappings(brb_story=brb_story)
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=False)
    mapping = dict(scope="COMPONENT_LITERATURE_REFERENCE_ONLY",
                   units="kN, m, s; stress in kN/m2; ratios dimensionless", components=cards)
    (folder / "Component_Parameter_Mapping.json").write_text(
        json.dumps(mapping, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    if not native:
        return mapping

    import openseespy.opensees as ops
    from components.validation.visual_materials import damper_history

    results = {"OpenSees": ops.version()}
    started = perf_counter()
    results["wall"] = _check_wall_materials(ops, cards["wall_material_reference"]["parameters"])
    results["wall"]["elapsed_s"] = perf_counter() - started
    started = perf_counter()
    fvd_parameters = cards["fvd"]["parameters"]
    fvd = damper_history(fvd_parameters["K"], fvd_parameters["Cd"], fvd_parameters["alpha"])
    fvd_rows = [dict(step=r["step"], time_s=r["time_s"], displacement_m=r["x"],
                     velocity_m_s=r["velocity_m_s"], force_kN=r["y"]) for r in fvd]
    fvd_elapsed = perf_counter() - started
    started = perf_counter()
    brb_rows = _check_brb(ops, cards["brb"]["parameters"])
    brb_elapsed = perf_counter() - started
    for key, rows, elapsed in (("FVD", fvd_rows, fvd_elapsed), ("BRB", brb_rows, brb_elapsed)):
        response_path = folder / f"{key}_Reference_Response.csv"
        with response_path.open("x", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        results[key.lower()] = dict(status="COMPLETED_SYNTHETIC_CYCLIC_CHECK", samples=len(rows),
                                    peak_force_kN=max(abs(r["force_kN"]) for r in rows),
                                    elapsed_s=elapsed, response=response_path.name)
    (folder / "Native_Reference_Checks.json").write_text(
        json.dumps(results, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="New directory for mapping and response files")
    parser.add_argument("--brb-story", type=int, default=1, help="Storey of the L012 reference frame")
    parser.add_argument("--native", action="store_true", help="Run the three complete reference-card checks")
    args = parser.parse_args()
    result = run_mapping(args.out, brb_story=args.brb_story, native=args.native)
    print(json.dumps(result, indent=2))
