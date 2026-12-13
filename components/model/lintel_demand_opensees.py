"""Lintel shear demand from an OpenSees elastic modal response-spectrum analysis of the converted (coupling-beam) model.

[REF L046 PEER TBI Guidelines v2.03 Table 4-3: effective coupling-beam stiffness for the elastic analysis stage]
[REF components/nbc105/clause_07_modal_response_spectrum.py (design spectral ordinate)]
[REF docs/source/components/model/lintel_demand_opensees.py.md]

Why: the hinge strength Vn = Vu/0.87 depends on the lateral system actually modelled (outrigger, belt truss, cap truss, dampers), so Vu from one
ETABS run goes stale when the input changes. This builds the elastic model with every lintel converted to the effective-stiffness coupling beam
(no hinge, rigid mid-span spring), solves the eigenproblem, and for each mode and axis applies the modal static force pattern Gamma_i Sa_i M phi_i,
reads the mid-span shear of every lintel, and combines modes by CQC. The result file has the same row schema as the ETABS envelope plus 'object',
so OPENSEES_LINTEL_DEMAND_JSON can point the nonlinear hinge sizing at it.

Limits: design spectrum without the NBC 7.3 base-shear scaling; gravity shear and P-Delta are not included (linear elastic, superposition);
accidental eccentricity is not applied; no ETABS member-design combinations; support case and mass policy are whatever the environment selects.
Not engineering acceptance.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

GRAVITY = 9.81


def cqc_matrix(omegas, zeta=0.05):
    n = len(omegas)
    rho = [[1.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            r = omegas[j] / omegas[i]
            rho[i][j] = 8 * zeta ** 2 * (1 + r) * r ** 1.5 / ((1 - r ** 2) ** 2 + 4 * zeta ** 2 * r * (1 + r) ** 2)
    return rho


def cqc_combine(values, rho):
    total = sum(values[i] * rho[i][j] * values[j] for i in range(len(values)) for j in range(len(values)))
    return math.sqrt(max(0.0, total))


def run_lintel_demand(folder, spectrum_config, *, basis="TBI", nmodes=30, axes=("X", "Y"), output_json=None, scratch_dir=None):
    """Build the converted elastic model, run the modal static solves and return the demand dict (also written when output_json is given)."""
    folder = Path(folder)
    os.environ["OPENSEES_LINTEL_BEAM_HINGE"] = basis
    import openseespy.opensees as ops
    from components.model.assembly import build_complete_model
    from components.response_spectrum.model_analysis import design_cd
    scratch = Path(scratch_dir or (Path(output_json).parent if output_json else folder))
    emap_path = scratch / "Lintel_Demand_Element_Map.json"
    built = build_complete_model(folder, mode="elastic", preload=False, limit_state=spectrum_config.get("limit_state", "ULS"), element_map_output=emap_path)
    emap = json.loads(emap_path.read_text(encoding="utf-8"))
    hinge_tags = {}
    for key, tags in emap.items():
        if key.startswith("AREA:"):
            for t in tags:
                if 9_000_000 <= int(t) < 9_500_000 and str(ops.eleType(int(t))) == "ZeroLength":
                    hinge_tags[key[5:]] = int(t)
    if not hinge_tags:
        raise ValueError("No converted lintels in the built model; check OPENSEES_LINTEL_BEAM_HINGE and the lintel object list")
    from components.shared.eigen_solver import solve_eigen
    ev = solve_eigen(ops, int(nmodes))   # PythonSparse; the bare ops.eigen default did not finish in 19 min on this model
    omegas = [math.sqrt(e) for e in ev]
    periods = [2 * math.pi / w for w in omegas]
    nodes = [int(n) for n in ops.getNodeTags()]
    mass = {n: [float(ops.nodeMass(n, d)) for d in range(1, 7)] for n in nodes}
    mass = {n: m for n, m in mass.items() if any(m)}
    zeta = float(spectrum_config.get("damping", 0.05))
    rho = cqc_matrix(omegas, zeta)
    ops.system("UmfPack"); ops.numberer("RCM"); ops.constraints("Transformation")
    ops.test("NormDispIncr", 1e-8, 10); ops.algorithm("Linear"); ops.integrator("LoadControl", 1.0); ops.analysis("Static")
    per_axis = {}
    modal_mass_ratio = {}
    for axis in axes:
        dof = {"X": 0, "Y": 1}[axis]
        total_mass = sum(m[dof] for m in mass.values())
        shear = {oid: [] for oid in hinge_tags}
        eff = 0.0
        for mode in range(1, len(omegas) + 1):
            phi = {n: [float(ops.nodeEigenvector(n, mode, d)) for d in range(1, 7)] for n in mass}
            num = sum(mass[n][d] * phi[n][d] * (1.0 if d == dof else 0.0) for n in mass for d in range(6))
            den = sum(mass[n][d] * phi[n][d] ** 2 for n in mass for d in range(6))
            gamma = num / den
            eff += num ** 2 / den
            sa = design_cd(periods[mode - 1], spectrum_config) * GRAVITY
            tag = 8_100_000 + 1000 * dof + mode
            ops.timeSeries("Constant", tag); ops.pattern("Plain", tag, tag)
            for n in mass:
                f = [mass[n][d] * phi[n][d] * gamma * sa for d in range(6)]
                if any(abs(x) > 0 for x in f):
                    ops.load(n, *f)
            if ops.analyze(1) != 0:
                raise RuntimeError(f"modal static solve failed: axis {axis} mode {mode}")
            for oid, et in hinge_tags.items():
                shear[oid].append(float(ops.eleResponse(et, "force")[2]))
            ops.remove("loadPattern", tag); ops.reset()
        modal_mass_ratio[axis] = eff / total_mass
        per_axis[axis] = {oid: cqc_combine(v, rho) for oid, v in shear.items()}
    plan_meta = json.loads(_find_objects().read_text(encoding="utf-8"))["objects"]
    rows = []
    for o in plan_meta:
        oid = str(o["id"])
        v = {a: per_axis[a][oid] for a in axes}
        gov = max(v, key=v.get)
        rows.append(dict(object=oid, story=o["story"], bay=o["bay"], vu_kN=round(v[gov], 1), governing_axis=gov,
                         **{f"v_{a}_kN": round(v[a], 1) for a in axes}))
    low = [a for a, r in modal_mass_ratio.items() if r < 0.90]
    result = dict(
        source="OpenSees elastic modal response spectrum on the converted coupling-beam model (CQC)", basis=basis, nmodes=len(omegas),
        periods_s=[round(p, 4) for p in periods[:10]], effective_modal_mass_ratio={a: round(r, 4) for a, r in modal_mass_ratio.items()},
        modal_mass_gate="PASS_90_PERCENT" if not low else "BELOW_90_PERCENT_" + "_".join(low) + "_increase_nmodes",
        spectrum_config={k: spectrum_config[k] for k in ("soil", "Z", "I", "rmu", "omegau", "omegas", "limit_state") if k in spectrum_config},
        geometry=dict(ln_m=2.0, depth_m=1.5, tw_m=0.6, fck_mpa=55.8), lintels=rows,
        limits="design spectrum, no NBC 7.3 base-shear scaling, no gravity shear, no P-Delta, no accidental eccentricity; not acceptance",
        stiffness_status=built.get("stiffness_basis") if isinstance(built, dict) else None)
    if output_json:
        Path(output_json).write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def _find_objects():
    from components.model.lintel_beam_hinge import _find
    return _find(Path("engineering/model_candidates/lintel_wall_objects.json"), "OPENSEES_LINTEL_OBJECTS_JSON")


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--folder", required=True)
    ap.add_argument("--spectrum", required=True, help="JSON with soil, Z, I, rmu, omegau, omegas, limit_state (the MRSM spectrum inputs)")
    ap.add_argument("--basis", default="TBI", choices=["TBI", "NAISH"])
    ap.add_argument("--nmodes", type=int, default=30)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    cfg = json.loads(Path(a.spectrum).read_text(encoding="utf-8-sig"))
    res = run_lintel_demand(a.folder, cfg, basis=a.basis, nmodes=a.nmodes, output_json=a.out)
    print("[LINTEL DEMAND]", json.dumps(dict(out=a.out, modal_mass_gate=res["modal_mass_gate"], max_vu_kN=max(r["vu_kN"] for r in res["lintels"]))), flush=True)


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    main()
