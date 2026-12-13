"""Re-size the outrigger FVD lot with a nonlinear exponent and a stroke taken from an elastic SDOF screen of the design motion.

[REF L116 Tan et al. 2014 (linear optimum Cd); L115 alpha bracket 0.3 to 1.0; L158 series damper-brace rule (K = rho Cd);
 L011 Ozkaya and Gurbuz 2026 (rated force Fmax)]
[REF docs/source/components/sections/fvd_nonlinear_resize.py.md]
Chain per direction: linear Cd per diagonal (Tan screen) -> energy-equivalent nonlinear Cd at stroke u0 and frequency omega ->
peak force Cd (omega u0)^alpha -> capacity check against Fmax -> K from the series rule. The stroke u0 comes from the first-mode cantilever
shape scaled by the elastic SDOF peak displacement of the record; it is a screen to be replaced by the native diagonal recording.
Research sizing only: not a calibration, capacity design, temperature or fatigue check, and not NBC acceptance.
"""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

from components.nbc105.constants import GRAVITY_M_S2

# [REF NBC 105:2025 §1.4, printed p. 7; record acceleration in g]
G = GRAVITY_M_S2
BETA1 = 1.8751040687119611   # first root of cos(b) cosh(b) = -1 (uniform cantilever)
SIGMA1 = 0.7340955137      # (cosh b + cos b) / (sinh b + sin b)


def read_at2_g(path):
    """Read acceleration in g and the time step from a project motion file.

    [REF docs/source/components/sections/fvd_nonlinear_resize.py.md motion input format]
    """
    dt, vals, seen = None, [], False
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().lower().startswith("time step"):
            dt = float(line.split(":")[1].split()[0]); seen = True; continue
        if seen:
            tok = line.split()
            if len(tok) == 2:           # "Time(sec)  Acc(g)" rows: the acceleration is the second column
                try:
                    float(tok[0]); vals.append(float(tok[1]))
                except ValueError:
                    pass
    if dt is None or not vals:
        raise ValueError("record has no Time Step line or samples")
    return vals, dt


def sdof_peak_response(acc_g, dt, period_s, zeta=0.025):
    """Return peak relative displacement in m using Newmark average acceleration.

    [REF docs/source/components/sections/fvd_nonlinear_resize.py.md linear SDOF screening]
    """
    return max(abs(u) for u, _, _ in sdof_history(acc_g, dt, period_s, zeta))


def sdof_history(acc_g, dt, period_s, zeta=0.025):
    """Yield each relative (u, v, a) in m, m/s and m/s² including the initial state.

    [REF docs/source/components/sections/fvd_nonlinear_resize.py.md linear SDOF screening]
    """
    if not (period_s > 0 and 0 <= zeta < 1 and dt > 0):
        raise ValueError("need period > 0, 0 <= zeta < 1, dt > 0")
    w = 2 * math.pi / period_s
    m, c, k = 1.0, 2 * zeta * w, w * w
    beta, gamma = 0.25, 0.5
    keff = k + gamma / (beta * dt) * c + m / (beta * dt * dt)
    u = v = 0.0
    a = -acc_g[0] * G
    yield u, v, a
    for ag in acc_g[1:]:
        p = -ag * G
        rhs = (p + m * (u / (beta * dt * dt) + v / (beta * dt) + (1 / (2 * beta) - 1) * a)
               + c * (gamma / (beta * dt) * u + (gamma / beta - 1) * v + dt * (gamma / (2 * beta) - 1) * a))
        un = rhs / keff
        vn = gamma / (beta * dt) * (un - u) + (1 - gamma / beta) * v + dt * (1 - gamma / (2 * beta)) * a
        an = (un - u) / (beta * dt * dt) - v / (beta * dt) - (1 / (2 * beta) - 1) * a
        u, v, a = un, vn, an
        yield u, v, a


def cantilever_mode1(x):
    """Evaluate the first uniform-cantilever mode and slope in z/H coordinates.

    [REF docs/source/components/sections/fvd_nonlinear_resize.py.md cantilever approximation]
    """
    b, s = BETA1, SIGMA1
    phi = math.cosh(b * x) - math.cos(b * x) - s * (math.sinh(b * x) - math.sin(b * x))
    dphi = b * (math.sinh(b * x) + math.sin(b * x) - s * (math.cosh(b * x) - math.cos(b * x)))
    return phi, dphi


def diagonal_stroke(sd_m, height_m, z_outrigger_m, arm_m, sin_diag):
    """Diagonal axial amplitude: first-mode rotation at the outrigger level x arm x sin(diagonal angle).

    Roof displacement = Gamma phi(1) Sd with Gamma phi(1) = 1.566 for a uniform cantilever; rotation = U phi'(x) / (H phi(1)).

    [REF components/sections/fvd_nonlinear_resize.py cantilever_mode1 and geometric stroke projection]
    """
    phi1, _ = cantilever_mode1(1.0)
    gamma = 0.7830                      # integral(phi)/integral(phi^2) for the normalisation above
    roof = gamma * phi1 * sd_m
    _, dphi = cantilever_mode1(z_outrigger_m / height_m)
    theta = roof * dphi / (height_m * phi1)
    return dict(roof_displacement_m=roof, rotation_rad=theta, stroke_m=theta * arm_m * sin_diag)


def resize(model, screen, sd_by_dir_m, omega_by_dir, alphas=(0.3, 0.4, 0.5, 0.7, 1.0), fmax_kN=None, z_outrigger_m=None, n_parallel=1):
    """Nonlinear Cd, K, peak force and capacity status per direction and exponent. ``screen`` is fvd_screening_from_model.screen_linear_fvd.

    ``n_parallel`` identical dampers act in parallel on each diagonal: they share the stroke, so forces, Cd and K add and the diagonal
    capacity is n_parallel x Fmax. Cd/K are reported per diagonal and per single damper.

    [REF components/sections/damped_outrigger_analysis.py and LITERATURE/Components/VERIFIED_SOURCE_VALUES.md damper source cards]
    """
    from components.sections import fvd_screening_from_model as scr
    from components.sections import damped_outrigger_analysis as dm
    from components.sections import modelling_validation_literature as ml
    from components.sections import verified_source_values as vsv
    n = int(n_parallel)
    if n < 1:
        raise ValueError('n_parallel must be >= 1')
    fmax = n * (float(vsv.value("ozkaya2026.fvd.Fmax")) if fmax_kN is None else float(fmax_kN))
    H = screen["height_m"]
    diags = scr.co_diagonal_geometry(model)
    out = []
    for d, dres in screen["directions"].items():
        ds = [x for x in diags if x["direction"] == d]
        zo = z_outrigger_m if z_outrigger_m is not None else sum(x["z_mid_m"] for x in ds) / len(ds)
        sin_d = sum(x["sin_theta"] for x in ds) / len(ds)
        arm = sum(x["arm_m"] for x in ds) / len(ds)
        kb = sum(x["kb_kN_m"] for x in ds) / len(ds)
        st = diagonal_stroke(sd_by_dir_m[d], H, zo, arm, sin_d)
        u0, w = st["stroke_m"], omega_by_dir[d]
        cd_lin = dres["Cd_per_diagonal_kN_s_m"]
        for a in alphas:
            cd = cd_lin / dm.equivalent_linear_cd(1.0, a, w, u0)
            peak = cd * (w * u0) ** a
            cap_ok = peak <= fmax
            cd_cap = cd if cap_ok else fmax / (w * u0) ** a
            rho = ml.l158_rho(cd=cd_cap, alpha=a, kb=kb, omega=w, delta_d0=u0, u_tot=u0)
            out.append(dict(direction=d, alpha=a, stroke_m=u0, velocity_m_s=w * u0, Cd_linear_kN_s_m=cd_lin,
                            Cd_energy_equivalent=cd, peak_force_kN=peak, capacity_ok=cap_ok,
                            Cd_capacity_limited=cd_cap, share_of_target_damping=cd_cap / cd, K_kN_m=rho * cd_cap, n_parallel=n, Cd_per_damper=cd_cap / n, K_per_damper=rho * cd_cap / n,
                            peak_force_per_damper_kN=peak / n, capacity_per_diagonal_kN=fmax,
                            rho=rho, zo_m=zo, rotation_rad=st["rotation_rad"], Sd_m=sd_by_dir_m[d]))
    return out


def stage_storey13_candidate(source, baseline, sizing_evidence, destination):
    """Stage the reviewed geometry and preliminary Storey 13 device sizing in a new case.

    [REF docs/source/components/sections/fvd_nonlinear_resize.py.md]
    The independent sizing evidence comes from a source-bound elastic screen.
    The manifest remains inactive for separate device qualification.
    """
    from components.inputs.output_contract import atomic_json
    from components.inputs.project_output_layout import IMPORT_COMPLETION, has_incomplete_import, verify_import_completion
    from components.nonlinear_time_history.device_recording import active_device_catalog
    from components.nonlinear_time_history.source_model_handoff import (
        source_file_fingerprints, stage_existing_model_sources,
    )
    from components.sections.damped_outrigger_analysis import equivalent_linear_cd
    from components.sections.mapping_audit import ASSEMBLED_MODEL_DATA, OVERRIDES
    from components.sections.modelling_validation_literature import l158_rho
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
    from components.model.input_identity import input_identity, verify_expected_outrigger_storeys
    from components.sections.fvd_placement import verify_diagonal

    source, baseline, destination = map(Path, (source, baseline, destination))

    def read(path):
        return json.loads(Path(path).read_bytes())

    evidence = read(sizing_evidence)
    if (evidence.get("status") != "INACTIVE_RESEARCH_CANDIDATE"
            or evidence.get("support_case") != "PHYSICAL_32"
            or evidence.get("gravity_preload") is not True):
        raise ValueError("Select the preloaded PHYSICAL_32 Storey 13 sizing evidence.")
    config_name = "OpenSees_Complete_Model_Config_V118.json"
    old_ids, source_ids = source_file_fingerprints(baseline), source_file_fingerprints(source)
    if has_incomplete_import(source):
        raise ValueError("The selected ETABS transfer is incomplete.")
    report_name = "OpenSees_Complete_Export_Report_V118.json"
    import_receipt = verify_import_completion(source, report_name=report_name,
                                              report_sha256=source_ids[report_name])
    evidence_ids = evidence["source_sha256"]
    if any(old_ids.get(key) != value for key, value in evidence_ids.items()):
        raise ValueError("The reference export does not match the sizing evidence.")
    reference, model = read(baseline / ASSEMBLED_MODEL_DATA), read(source / ASSEMBLED_MODEL_DATA)
    case = verify_expected_outrigger_storeys(input_identity(model), [13])
    if case["n_storeys"] != 25 or case["cap_truss_storeys"] != [25]:
        raise ValueError("Expected the 25-storey Storey 13 case with cap truss.")
    if reference.pop("config_sha256") != old_ids[config_name] or model.pop("config_sha256") != source_ids[config_name]:
        raise ValueError("An assembled model does not match its saved configuration.")
    material_review = {"nonlinear_materials_file", "nonlinear_wall_fsam_tags",
                       "nonlinear_parameters_review_basis", "nonlinear_parameters_reviewed"}
    current_cfg, old_cfg = read(source / config_name), read(baseline / config_name)
    if model != reference or any(
            current_cfg.get(key) != old_cfg.get(key)
            for key in (current_cfg.keys() | old_cfg.keys()) - material_review):
        raise ValueError("The elastic sizing basis changed. Re-run the elastic screen on this source.")

    # Recompute the selected exponent's dashpot and series spring from the
    # saved elastic axial amplitude and tuned equivalent-linear coefficient.
    values = {}
    for axis in ("X", "Y"):
        row = evidence["selected"][axis]
        omega = 2 * math.pi / evidence["modal_directions"][axis]["period_s"]
        amplitude = row["terminal_reference_amplitude_mm"] / 1000
        alpha = row["alpha"]
        cd = row["linear_target_Cd_kN_s_m"] / equivalent_linear_cd(1.0, alpha, omega, amplitude)
        stiffness = l158_rho(cd=cd, alpha=alpha, kb=row["source_brace_EA_over_L_kN_m"],
                            omega=omega, delta_d0=amplitude, u_tot=amplitude) * cd
        if not all(math.isclose(actual, row[key], rel_tol=1e-8) for key, actual in (("K", stiffness), ("Cd", cd))):
            raise ValueError(f"{axis} candidate coefficients differ from the saved calculations.")
        values[axis] = {"K": stiffness, "Cd": cd, "alpha": alpha, "weight_reviewed": False}

    prior = read(source / OVERRIDES) if (source / OVERRIDES).is_file() else {}
    if prior.get("active"):
        raise ValueError("Select an inactive baseline so an approved scenario cannot be replaced.")
    preserved = {key: value for key, value in prior.get("assignments", {}).items()
                 if value.get("target") not in ("FVD_MAXWELL", "BRB_STEEL02")}
    citation = ("Tan et al. 2014 doi:10.1007/s11803-014-0231-3; Malik and Kolay 2023 "
                "doi:10.1002/tal.2003 Eq. 5; De Domenico and Hajirasouliha 2021 "
                "doi:10.1007/s10518-021-01152-7. See source-bound sizing evidence.")
    seen = set()
    for item in evidence["placement"]:
        tag = item["solver_tag"]
        index = tag - FRAME_SOLVER_TAG_BASE
        if not 0 <= index < len(model["frames"]):
            raise ValueError(f"Unknown solver segment {tag}.")
        frame = model["frames"][index]
        key = f"SOLVER:{tag}"
        nodes = [item["node_i"], item["node_j"]]
        if (key in seen or item["storey"] != 13 or frame["category"] != "BRACE"
                or str(frame["object"]) != str(item["object"]) or frame["nodes"] != nodes):
            raise ValueError(f"Unmatched Storey 13 diagonal {tag}.")
        verify_diagonal(model, nodes, 13, item["direction"])
        seen.add(key)
        # Remove a competing source-level mapping on this exact brace only.
        preserved.pop(f"FRAME:{frame['object']}", None)
        preserved[key] = dict(target="FVD_MAXWELL", parameters=values[item["direction"]],
            source_property=frame["properties"]["section"], source_frame=str(frame["object"]),
            source_nodes=nodes, source_model_sha256=source_ids[ASSEMBLED_MODEL_DATA],
            citation=citation, status="candidate; not calibrated")
    if len(seen) != 20:
        raise ValueError("Expected 20 unique exterior diagonal selections.")
    scenario = dict(schema_version=125, active=False, assignments=preserved,
                    note="Storey 13 candidate. Verify project force, stroke, rate, connections and weights before activation.")
    devices = active_device_catalog(source, model["frames"], scenario=scenario, include_inactive=True)
    if len(devices) != len(seen):
        raise ValueError("The staged device selection is incomplete.")
    destination.mkdir(parents=True, exist_ok=False)
    stage_existing_model_sources(source, destination, expected_fingerprints=source_ids)
    if import_receipt:
        staged_receipt = destination / IMPORT_COMPLETION
        staged_receipt.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / IMPORT_COMPLETION, staged_receipt)
    if prior:
        atomic_json(destination / "Previous_Inactive_Overrides.json", prior)
    atomic_json(destination / OVERRIDES, scenario)
    shutil.copy2(sizing_evidence, destination / "Storey13_FVD_Sizing_Evidence.json")
    material = current_cfg.get("nonlinear_materials_file")
    for name in ("OpenSees_Complete_Nonlinear_Model.py",
                 material if material and Path(material).name == material else None):
        if name and (source / name).is_file():
            shutil.copy2(source / name, destination / name)
    receipt = dict(status="INACTIVE_RESEARCH_CANDIDATE", candidate_count=len(devices),
                   sizing_model_sha256=old_ids[ASSEMBLED_MODEL_DATA],
                   staged_model_sha256=source_ids[ASSEMBLED_MODEL_DATA],
                   equivalent_elastic_basis=True, calibrated=False, etabs_import_completion=import_receipt,
                   peak_force_kN={axis: max(row["peak_force_kN"] for row in evidence["placement"] if row["direction"] == axis) for axis in values},
                   reference_force_kN=evidence["reference_force_kN"], parameters=values)
    atomic_json(destination / "Storey13_FVD_Candidate_Receipt.json", receipt)
    return receipt


def launch(parent, source):
    """Select the elastic evidence and create a new inactive research case.

    [REF docs/source/components/sections/fvd_nonlinear_resize.py.md]
    """
    from datetime import datetime
    from tkinter import filedialog, messagebox

    baseline = filedialog.askdirectory(parent=parent, title="Select the exact export used for elastic FVD sizing")
    if not baseline:
        return
    evidence = filedialog.askopenfilename(parent=parent,
        title="Select the independently produced Storey13_FVD_Sizing_Evidence.json",
        filetypes=[("Sizing JSON", "*.json")])
    if not evidence:
        return
    output_parent = filedialog.askdirectory(parent=parent, title="Select a folder for the new inactive FVD case")
    if not output_parent:
        return
    destination = Path(output_parent) / datetime.now().strftime("Storey13_FVD_Draft_%Y%m%d_%H%M%S_%f")
    try:
        result = stage_storey13_candidate(source, baseline, evidence, destination)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        messagebox.showerror("Cannot stage FVD sizing", str(exc), parent=parent)
        return
    messagebox.showinfo("Inactive Storey 13 FVD candidate",
        f"Saved {result['candidate_count']} source-bound links for review.\n{destination}",
        parent=parent)


def main(argv=None):
    """Stage a source-bound candidate without running a full nonlinear history.

    [REF docs/source/components/sections/fvd_nonlinear_resize.py.md]
    """
    import argparse

    parser = argparse.ArgumentParser(description="Stage an independent Storey 13 FVD sizing")
    parser.add_argument("source", type=Path, help="Current assembled export folder")
    parser.add_argument("baseline", type=Path, help="Exact export used for the elastic sizing")
    parser.add_argument("sizing_evidence", type=Path, help="Storey13_FVD_Sizing_Evidence.json")
    parser.add_argument("destination", type=Path, help="New isolated scenario folder")
    args = parser.parse_args(argv)
    print(json.dumps(stage_storey13_candidate(args.source, args.baseline, args.sizing_evidence,
                                             args.destination), indent=2))


if __name__ == "__main__":
    main()
