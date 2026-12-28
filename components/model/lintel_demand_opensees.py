"""Lintel shear demand from an OpenSees elastic modal response-spectrum analysis of the converted (coupling-beam) model.

[REF L046 PEER TBI Guidelines v2.03 Table 4-3: effective coupling-beam stiffness for the elastic analysis stage]
[REF components/nbc105/clause_07_modal_response_spectrum.py (design spectral ordinate)]
[REF docs/source/components/model/lintel_demand_opensees.py.md]

Why: the hinge strength Vn = Vu/0.87 depends on the lateral system actually modelled (outrigger, belt truss, cap truss, dampers), so Vu from one
ETABS run goes stale when the input changes. This builds the elastic model with every lintel converted to the effective-stiffness coupling beam
(no hinge, rigid mid-span spring), solves the eigenproblem, and for each mode and axis applies the modal static force pattern Gamma_i Sa_i M phi_i,
reads the mid-span shear of every lintel, and combines modes by CQC. The result file has the same row schema as the ETABS envelope plus 'object',
so OPENSEES_LINTEL_DEMAND_JSON can point the nonlinear hinge sizing at it.

Limits: design spectrum without the NBC 7.5 base-shear scaling; gravity shear and P-Delta are not included (linear elastic, superposition);
accidental eccentricity is not applied; no ETABS member-design combinations; support case and mass policy are whatever the environment selects.
Not engineering acceptance.
"""
from __future__ import annotations

import json
import math
import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


@contextmanager
def _converted_model(basis):
    key = "OPENSEES_LINTEL_BEAM_HINGE"
    previous = os.environ.get(key)
    try:
        os.environ[key] = "OFF" if basis == "SHELL" else basis
        yield
    finally:
        if previous is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = previous


def cqc_matrix(omegas, zeta=0.05):
    """Return the correlation matrix for positive frequencies in rad/s.

    [REF components/nbc105/clause_07_modal_response_spectrum.py cqc_correlation_matrix]
    """
    from components.nbc105.clause_07_modal_response_spectrum import cqc_correlation_matrix
    return cqc_correlation_matrix(omegas, zeta)


def cqc_combine(values, rho):
    """Combine signed modal shears in kN.

    [REF components/response_spectrum/model_analysis.py combine]
    """
    from components.response_spectrum.model_analysis import combine
    result = float(combine(values, rho))
    if not math.isfinite(result):
        raise ValueError("Nonfinite CQC shear")
    return result


def spectrum_inputs(config):
    """Validate the same inputs used by design_cd before a potentially long build.

    [REF components/response_spectrum/model_analysis.py design_cd]
    """
    from components.response_spectrum.model_analysis import design_cd
    if not isinstance(config, dict):
        raise ValueError("Expected a spectrum JSON object")
    state = config.get("limit_state")
    if state not in ("ULS", "SLS"):
        raise ValueError("Spectrum limit_state must be ULS or SLS")
    inputs = dict(limit_state=state, soil=config.get("soil"), damping=config.get("damping", 0.05))
    required = ("rmu", "omegau") if state == "ULS" else ("omegas",)
    for key in ("Z", "I", "rmu", "omegau", "omegas", "damping"):
        if key not in config and key not in ("Z", "I", "damping", *required):
            continue
        value = config.get(key, inputs.get(key))
        if type(value) not in (int, float, str) or not math.isfinite(float(value)) or float(value) <= 0:
            raise ValueError(f"Spectrum {key} must be finite and positive")
        inputs[key] = float(value)
    cqc_matrix([1.0], inputs["damping"])
    design_cd(1.0, inputs)
    return inputs


def run_lintel_demand(folder, spectrum_config, *, basis="TBI", nmodes=30, axes=("X", "Y"), output_json=None, scratch_dir=None):
    """Own a fresh elastic domain. Only biaxial results can be selected for hinge sizing.

    [REF NBC105-2025 §§7.2–7.4, pp. 40–41]
    """
    from components.inputs.output_contract import atomic_json
    from components.model.assembly import build_complete_model
    from components.model.lintel_beam_hinge import DATA_FILENAME, compare_etabs_envelope, lintel_objects, model_identity
    from components.shared.eigen_solver import validated_mode_count
    import openseespy.opensees as ops

    folder = Path(folder)
    if output_json and Path(output_json).resolve() in {
        (folder / name).resolve() for name in (DATA_FILENAME, "OpenSees_Complete_Model_Config_V118.json")
    }:
        raise ValueError("Lintel output must be separate from model inputs")
    axes = tuple(axes)
    if basis not in ("TBI", "NAISH") or not axes or len(set(axes)) != len(axes) or set(axes) - {"X", "Y"}:
        raise ValueError("Select TBI or NAISH and distinct X or Y axes")
    nmodes = validated_mode_count(nmodes)
    cfg = spectrum_inputs(spectrum_config)
    from components.model.input_identity import input_identity
    identity = model_identity(folder)
    payload = json.loads((folder / DATA_FILENAME).read_bytes())
    case, geometry = input_identity(payload), lintel_geometry(payload, lintel_objects())
    if scratch_dir is not None:
        Path(scratch_dir).mkdir(parents=True, exist_ok=True)
    try:
        with TemporaryDirectory(dir=scratch_dir) as scratch, _converted_model(basis):
            built = build_complete_model(folder, mode="elastic", preload=False, limit_state=cfg["limit_state"],
                                         element_map_output=Path(scratch) / "element_map.json")
        # preload=False skips the gravity solve, but assembly still installs Linear
        # patterns. A unit LoadControl step would apply all of them to every mode.
        for tag in ops.getPatterns():
            ops.remove("loadPattern", tag)
        if ops.getPatterns():
            raise RuntimeError("Could not isolate the modal loads")
        result = _solve(ops, built, cfg, nmodes, axes)
    finally:
        ops.wipe()
    if identity != model_identity(folder):
        raise RuntimeError("Model changed during the lintel analysis")
    result.update(identity, geometry=geometry, basis=basis, spectrum_config=cfg, support_case=built["gravity_support_strategy"],
                  seismic_mass_policy=built["seismic_mass_policy"], stiffness_status=built.get("stiffness_basis"))
    result["input_identity"] = case
    result["damper_hosts"] = built.get("damper_hosts")
    result["etabs_comparison"] = compare_etabs_envelope(result["lintels"], identity=case, model_dir=folder)
    if output_json:
        atomic_json(output_json, result)
    return result


def lintel_geometry(payload, objects):
    """Span, depth, thickness (m) and fck (MPa) shared by the coupling beams, read from the shells of the model.

    A size that differs between beams is left out. The hinge plan then reads it from each beam.
    [REF docs/source/components/model/lintel_demand_opensees.py.md]
    """
    sizes = []
    for oid in objects:
        cells = [s for s in payload.get("shells", ()) if str(s["object"]) == str(oid)]
        if not cells:
            raise ValueError(f"lintel {oid} has no shell in the model")
        points = [payload["nodes"][str(n)] for s in cells for n in s["nodes"]]
        x, y, z = (max(p[k] for p in points) - min(p[k] for p in points) for k in range(3))
        name = cells[0]["properties"]["material"]
        if not name.startswith("M") or not name[1:].isdigit():
            raise ValueError(f"lintel {oid}: no concrete grade in the material name {name}")
        sizes.append(dict(ln_m=round(max(x, y), 6), depth_m=round(z, 6), tw_m=cells[0]["properties"]["thickness"], fck_mpa=float(name[1:])))
    shared = {key: value for key, value in sizes[0].items() if all(math.isclose(row[key], value, abs_tol=1e-6) for row in sizes)}
    if "fck_mpa" not in shared:
        raise ValueError("The coupling beams need one concrete grade")
    return shared


def _modal_scale(gammas):
    """Use the largest signed participation so every multiplier has magnitude at most one."""
    if not all(math.isfinite(g) for g in gammas.values()):
        raise ValueError("Nonfinite modal participation")
    reference = max(gammas.values(), key=abs)
    return reference, {axis: g / reference if reference else 0. for axis, g in gammas.items()}


def _solve(ops, built, cfg, nmodes, axes):
    from components.model.lintel_beam_hinge import JAMB_CONNECTION, lintel_objects
    from components.nbc105.clause_07_modal_response_spectrum import modal_participation_profile, modal_combination_readiness
    from components.nbc105.constants import GRAVITY_M_S2
    from components.response_spectrum.model_analysis import design_cd
    from components.shared.eigen_solver import solve_eigen

    objects = lintel_objects()
    tags = built.get("lintel_hinge_tags", {})
    if set(tags) != set(objects) or len(set(tags.values())) != len(objects):
        raise ValueError("Expected exactly one distinct shear hinge per converted lintel")
    omegas = [math.sqrt(e) for e in solve_eigen(ops, nmodes)]
    periods = [2 * math.pi / w for w in omegas]
    # Check the frequency restriction independently, before any modal mass credit.
    readiness = modal_combination_readiness(mass_percent=0, highest_frequency_hz=1 / min(periods))
    if "MISSING_MASS_CORRECTION_NOT_VERIFIED" in readiness["missing"]:
        raise ValueError("Modes at or above 33 Hz require missing-mass correction before CQC")
    rho = cqc_matrix(omegas, cfg["damping"])
    mass = {n: ops.nodeMass(n) for n in ops.getNodeTags()}
    mass = {n: m for n, m in mass.items() if any(m)}
    dofs = {a: "XY".index(a) for a in axes}
    totals = {a: math.fsum(m[d] for m in mass.values()) for a, d in dofs.items()}
    if any(not math.isfinite(m) or m <= 0 for m in totals.values()):
        raise ValueError("Missing or invalid horizontal seismic mass")
    ops.wipeAnalysis()
    ops.system("UmfPack")
    ops.numberer("RCM")
    ops.constraints("Transformation")
    ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    shear = {a: {oid: [] for oid in tags} for a in axes}
    participation = {a: [] for a in axes}
    for mode, period in enumerate(periods, 1):
        phi = {n: ops.nodeEigenvector(n, mode) for n in mass}
        den = math.fsum(m[d] * phi[n][d] ** 2 for n, m in mass.items() for d in range(6))
        if not math.isfinite(den) or den <= 0:
            raise ValueError(f"Invalid generalized mass for mode {mode}")
        sa = design_cd(period, cfg) * GRAVITY_M_S2
        gammas = {}
        for axis, dof in dofs.items():
            num = math.fsum(m[dof] * phi[n][dof] for n, m in mass.items())
            gammas[axis] = num / den
            participation[axis].append(100 * num * gammas[axis] / totals[axis])
        # Elastic, unloaded hinge-sizing domain only. For this mode M phi Sa is common
        # to X and Y. Restore signs BEFORE CQC. Never superpose nonlinear histories.
        # [REF docs/source/components/model/lintel_demand_opensees.py.md]
        gamma, ratios = _modal_scale(gammas)
        tag = 8_100_000 + 2 * mode
        ops.timeSeries("Constant", tag)
        ops.pattern("Plain", tag, tag)
        for n, m in mass.items():
            f = [m[d] * phi[n][d] * gamma * sa for d in range(6)]
            if any(f):
                ops.load(n, *f)
        if ops.analyze(1) != 0:
            raise RuntimeError(f"modal static solve failed: axes {axes} mode {mode}")
        for oid, et in tags.items():
            force = float(ops.eleResponse(et, "force")[2])
            for axis, ratio in ratios.items():
                shear[axis][oid].append(force * ratio)
        ops.remove("loadPattern", tag)
        ops.remove("timeSeries", tag)
        ops.reset()
    profiles = {a: modal_participation_profile(p, direction=a) for a, p in participation.items()}
    low = [a for a in ("X", "Y") if a not in profiles or not profiles[a]["minimum_90_percent_met"]]
    if len(axes) < 2:
        gate = "INCOMPLETE_AXES_run_X_and_Y"
    else:
        gate = "PASS_90_PERCENT" if not low else "BELOW_90_PERCENT_" + "_".join(low) + "_increase_nmodes"
    rows = []
    for oid, obj in objects.items():
        v = {a: cqc_combine(shear[a][oid], rho) for a in axes}
        gov = max(v, key=v.get)
        rows.append(dict(object=oid, story=obj["story"], bay=obj["bay"], vu_kN=v[gov], governing_axis=gov,
                         **{f"v_{a}_kN": v[a] for a in axes}))
    return dict(
        source="OpenSees elastic modal response spectrum on the converted coupling-beam model (CQC)",
        nmodes=len(omegas), periods_s=periods, modal_static_solves=len(omegas),
        effective_modal_mass_ratio={a: p["total_percent"] / 100 for a, p in profiles.items()},
        first_mode_at_90_percent={a: p["first_mode_meeting_90_percent"] for a, p in profiles.items()},
        modal_mass_gate=gate, gravity_patterns_removed=True, jamb_connection=JAMB_CONNECTION,
        lintels=rows,
        limits="No NBC 7.5 scaling, gravity shear, P-Delta or accidental eccentricity. Candidate only.")


def main(argv=None):
    """Run the command-line interface.

    [REF docs/source/components/model/lintel_demand_opensees.py.md]
    """
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--folder", required=True)
    ap.add_argument("--spectrum", required=True, help="JSON with soil, Z, I, rmu, omegau, omegas, limit_state (the MRSM spectrum inputs)")
    ap.add_argument("--basis", default="TBI", choices=["TBI", "NAISH"])
    ap.add_argument("--nmodes", type=int, default=30)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    cfg = json.loads(Path(a.spectrum).read_text(encoding="utf-8-sig"))
    if Path(a.out).resolve() == Path(a.spectrum).resolve():
        ap.error("Spectrum and output must be different files")
    res = run_lintel_demand(a.folder, cfg, basis=a.basis, nmodes=a.nmodes, output_json=a.out)
    summary = dict(out=a.out, modal_mass_gate=res["modal_mass_gate"], mass=res["effective_modal_mass_ratio"],
                   max_vu_kN=max(r["vu_kN"] for r in res["lintels"]), etabs=res["etabs_comparison"])
    print("[LINTEL DEMAND]", json.dumps(summary), flush=True)

    return 0 if res["modal_mass_gate"] == "PASS_90_PERCENT" else 2


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    raise SystemExit(main())
