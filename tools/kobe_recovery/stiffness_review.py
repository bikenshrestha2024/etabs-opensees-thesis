"""Use launchers 39–42 on archived M6 data without rebuilding the tower.

[REF stiffness_review.py.md] Units kN, m, s. Inputs retain their original state.
"""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from scipy.sparse import diags, load_npz
from scipy.sparse.linalg import splu

from components.nbc105.constants import GRAVITY_M_S2
from components.validation import (
    nodal_transfer,
    stiffness_history,
    storey_stiffness_profile,
)
from components.validation.stiffness_sensitivity import REFERENCE_SHEAR_FRACTION

from . import nodal_phases
from .inverted_design import COMMON, check, read, sha


def snapshot(nodes, elements):
    """Convert only the static gravity receipt to launcher's six-DOF snapshot."""
    mp = []
    for n, v in nodes.items():
        check(len(v["parents"]) == int(bool(v["tied"])), "Ambiguous parent")
        if v["tied"]:
            mp.append(
                {"retained": v["parents"][0], "constrained": n, "dofs": v["tied"]}
            )
    return {
        "state": "M6 seismic gravity preload",
        "nodes": {i: v["xyz"] for i, v in nodes.items()},
        "ndf": dict.fromkeys(nodes, 6),
        "fixed": {i: v["fixed"] for i, v in nodes.items() if v["fixed"]},
        "applied": {i: v["load"] for i, v in nodes.items()},
        "reaction": {i: v["reaction"] for i, v in nodes.items()},
        "mp": mp,
        "elements": {
            i: {"type": v["kind"], "nodes": v["nodes"], "force": v["actions"]}
            for i, v in elements.items()
        },
    }


def transfer(folder, nodes, elements, anchors):
    """Use 39 for nodal forces and diaphragms, original operators for base cuts."""
    base = read(folder / "Domain/Base_Transfer.json")
    stations = {i for i, v in nodes.items() if tuple(v["tied"]) == nodal_phases.ALL}
    fixed = {i for i, v in nodes.items() if tuple(v["fixed"]) == nodal_phases.ALL}
    check(
        fixed == set(anchors) == set(base["anchors"]) and len(fixed) == 32, "Supports"
    )
    check(stations == set(map(int, base["stations"])), "Wrong transfer stations")
    result = nodal_transfer.analyse(snapshot(nodes, elements))
    # The generic rigid-link assumption for the base stations is inapplicable.
    # Retain only diaphragm closures. Use the actual support operators separately.
    _, cut = nodal_phases.supports(
        folder, nodes, {i: v["reaction"] for i, v in nodes.items()}
    )
    return {
        "status": result["status"],
        "counts": result["counts"],
        "free_dof_imbalance": result["free_dof_imbalance"],
        "consistency": result["consistency"],
        "physical_supports": len(fixed),
        "base_stations": len(stations),
        "base_cut": cut,
        "diaphragms": [v for v in result["retained"] if v["retained"] not in fixed],
        "joints": [v for v in result["interfaces"] if v["node"] in (1204, 1208, 4860)],
    }


def reference(mass, eq, heights, floors):
    """Use launcher 40's fraction and mass-height shape on transformed equations."""
    ids = np.asarray(eq, dtype=int)
    check(
        len(set(ids)) == len(ids) == len(heights)
        and np.all((ids >= 0) & (ids < mass.shape[0]))
        and np.all(heights > 0),
        "Invalid translation ownership",
    )
    influence = np.zeros(mass.shape[0])
    influence[ids] = 1.0
    total = float(influence @ (mass @ influence))
    influence[ids] = heights
    rhs = mass @ influence
    check(
        total > 0 and np.all(rhs[ids] >= 0) and sum(rhs[ids]) > 0, "Invalid moving mass"
    )
    rhs *= total * GRAVITY_M_S2 * REFERENCE_SHEAR_FRACTION / sum(rhs[ids])
    # At a storey base, sum loads strictly above the lower floor line.
    lower = np.r_[0.0, floors[:-1]]
    shear = np.array([rhs[ids[heights > z + 1e-8]].sum() for z in lower])
    return rhs, shear, total


def profile(axis, floors, u, shear):
    """Apply 41 to the full ordered list, never skip an invalid drift."""
    du = np.diff(np.r_[0.0, u])
    check(np.isfinite(du).all() and np.all(du > 0), "Invalid incremental drift")
    stiffness = shear / du
    check(np.isfinite(stiffness).all() and np.all(stiffness > 0), "Invalid stiffness")
    data = storey_stiffness_profile.screen(
        {("M6", axis): list(enumerate(stiffness.tolist(), start=1))}
    )
    for i, row in enumerate(data["rows"]):
        row.update(
            height_m=float(floors[i]), shear_kN=float(shear[i]), drift_m=float(du[i])
        )
    return {
        "axis": axis,
        "roof_mm": float(1000 * u[-1]),
        "flagged_storeys": [row["storey"] for row in data["soft_storeys"]],
        "min_adjacent": min(r["ratio_to_above"] for r in data["rows"][:-1]),
        "min_three": min(r["ratio_to_three_above_mean"] for r in data["rows"][:-3]),
        "rows": data["rows"],
    }


def static(folder, nodes):
    """Linear increments about the captured preload. Same K for both load choices."""
    k, m = (load_npz(folder / name) for name in ("K.npz", "M.npz"))
    check(k.shape == m.shape and np.all(k.diagonal() > 0), "Invalid matrices")
    d = diags(k.diagonal() ** -0.5)
    lu = splu((d @ k @ d).tocsc())
    masters = sorted(
        (v for v in nodes.values() if tuple(v["fixed"]) == nodal_phases.OUT),
        key=lambda v: v["xyz"][2],
    )
    free = [v for v in nodes.values() if not (v["fixed"] or v["tied"])]
    floors = np.array([v["xyz"][2] for v in masters])
    check(len(floors) == 25 and np.all(np.diff(floors) > 0), "Storey coverage")
    cases = []
    for index, axis in enumerate("XY"):
        for basis, owners in (("diaphragms", masters), ("distributed", masters + free)):
            eq = [v["eq"][index] for v in owners]
            z = np.array([v["xyz"][2] for v in owners])
            rhs, shear, total = reference(m, eq, z, floors)
            u = d @ lu.solve(d @ rhs)
            error = float(abs(k @ u - rhs).max())
            check(error <= min(nodal_phases.LIMITS), "Incremental equilibrium residual")
            row = profile(axis, floors, u[eq[: len(masters)]], shear)
            row.update(basis=basis, moving_mass_t=total, max_residual_kN_or_kNm=error)
            cases.append(row)
    return cases


def history(t, roof_mm, base_reaction):
    """42 uses kN/m. Internal restoring sign opposes layout_screen.response's reaction."""
    cycles, threshold = stiffness_history.half_cycles(
        t.tolist(), (roof_mm / 1000.0).tolist(), (-base_reaction).tolist()
    )
    summary = stiffness_history.summarise(cycles)
    return dict(**summary, reversal_m=threshold, cycles=cycles)


def split_cycles(cycles, time, components):
    """Project signed force changes onto one common roof displacement increment."""
    for c in cycles:
        i, j = np.searchsorted(time, [c["t_start"], c["t_end"]])
        du = c["u_end"] - c["u_start"]
        parts = {key: float((v[j] - v[i]) / du) for key, v in components.items()}
        check(
            np.isclose(
                sum(parts.values()), c["secant_stiffness"], rtol=1e-8, atol=1e-6
            ),
            "Modal projection mismatch",
        )
        c["contribution_kN_per_m"] = parts


def decompose(folder, motion, step, data, rows, tags):
    """Replay nominal channels. Split modal spring, damping and device actions only."""
    from . import layout_screen as s
    from . import suite_inputs

    record = suite_inputs.load_pair(s.DEFAULT_RECORDS, "Kobe", motion["assignment"])
    check(s.identity(folder, "M6", record) == motion, "Motion or basis changed")
    modes, links = s.basis(folder, "M6")
    check([v["tag"] for v in links] == tags, "Inconsistent force order")
    modes["axial"] = modes["Inverted"]
    n = len(modes["periods"])
    accel = np.column_stack((record.x_m_s2, record.y_m_s2))[: len(data["time_s"])]
    _, (state, u, _, base, *_) = s.solve(
        modes, accel, record.dt_s, np.full(len(tags), float(COMMON)), step / 1000
    )
    for x, key in (
        (base, "base_kN"),
        (u[:, -1], "roof_mm"),
        (state[:, 2 * n :], "force_kN"),
    ):
        check(
            x.shape == data[key].shape
            and np.allclose(x, data[key], rtol=1e-9, atol=1e-7),
            "Reduced replay changed",
        )
    for axis, row in enumerate(rows):
        dominant = int(np.argmax(abs(modes["gammas"][:, axis])))
        row["dominant_mode"] = dominant + 1
        # Linear decomposition of the saved state, without reintegrating partial systems.
        projection = {}
        for key, cols in (
            ("dominant_spring", dominant),
            ("modal_damping", slice(n, 2 * n)),
            ("devices", slice(2 * n, None)),
        ):
            part = np.zeros_like(state)
            part[:, cols] = state[:, cols]
            projection[key] = -s.response(modes, accel, part)[2][:, axis]
        part = np.zeros_like(state)
        part[:, :n] = state[:, :n]
        part[:, dominant] = 0
        projection["other_springs"] = -s.response(modes, accel, part)[2][:, axis]
        split_cycles(row["cycles"], data["time_s"], projection)


def reduced(root, schedule):
    """Only paired, complete Kobe reduced histories, preserving C and input identities."""
    from .layout_screen import SCALES

    folder = root / "Sensitivity"
    doc = read(folder / "Report.json")
    selected = {
        name.replace("\\", "/"): digest for name, digest in doc["inputs"].items()
    }
    check(
        selected["Layouts_Study/Common/Selected/M6.json"] == schedule,
        "Selection mismatch",
    )
    motions = doc["motions"]
    check(
        len(motions) == 2
        and {v["assignment"] for v in motions} == {"XY", "YX"}
        and all(v["layout"] == "M6" and v["event"] == "Kobe" for v in motions)
        and motions[0]["x_sha256"] == motions[1]["y_sha256"]
        and motions[0]["y_sha256"] == motions[1]["x_sha256"],
        "Kobe pairing",
    )
    result = []
    for v in motions:
        order = v["assignment"]
        cases = [p for p in doc["peaks"] if p["orientation"] == order]
        step = min(p["step_ms"] for p in cases)
        cases = [p for p in cases if p["step_ms"] == step]
        check(
            sorted(p["cd"] for p in cases)
            == sorted(COMMON * factor for factor in SCALES),
            "Missing C histories",
        )
        for p in cases:
            name = p["file"]
            digest = doc["artifacts"][name]
            check(
                name == f"{order}_{p['cd']:g}_{step * 1000:g}us.npz"
                and sha(folder / name) == digest,
                "History identity",
            )
            with np.load(folder / name) as data:
                t, roof, base = (data[k] for k in ("time_s", "roof_mm", "base_kN"))
                check(
                    roof.shape == base.shape == (len(t), 2)
                    and t[0] == 0
                    and np.isclose(t[-1], v["duration_s"])
                    and np.allclose(np.diff(t), v["dt_s"]),
                    "Incomplete clock",
                )
                for j, axis in enumerate("XY"):
                    result.append(
                        dict(
                            assignment=order,
                            axis=axis,
                            cd=round(p["cd"], 8),
                            step_ms=step,
                            sha256=digest,
                            **history(t, roof[:, j], base[:, j]),
                        )
                    )
                if p["cd"] == COMMON:
                    decompose(
                        root.parents[2] / "Layouts_Study/Diagonal/Apex",
                        v,
                        step,
                        data,
                        result[-2:],
                        doc["channels"]["force_kN"],
                    )
    return result


def audit(home):
    """Cross-check captures and sensitivity receipts before combining diagnostics."""
    root = home / nodal_phases.ROOT
    folder = root / "InvertedCommon"
    schedule = sha(home / "Layouts_Study/Common/Selected/M6.json")
    capture = sha(folder / "Capture.json")
    report = read(folder / "Report.json")
    state = read(folder / "Capture.json")
    check(
        report["status"] == "SCREEN_COMPLETE"
        and report["capture_sha256"] == capture
        and state["scope"]["layout"] == "M6"
        and state["scope"]["model_sha256"] == report["model_sha256"]
        and state["gravity"]["gravity_frozen"]
        and state["gravity_factors"] == report["gravity_factors"]
        and state["scope"]["schedule_sha256"] == schedule == report["schedule_sha256"]
        and sha(folder / "Schedule.json") == schedule
        and sha(folder / "Domain/Base_Transfer.json")
        == report["inputs_sha256"]["Base_Transfer.json"]
        and all(
            sha(folder / p) == state["files"][p]
            for p in ("K.npz", "M.npz", "Native.json")
        ),
        "M6 preload source mismatch",
    )
    raw = read(folder / "Native.json")
    nodes = {int(k): v for k, v in raw["nodes"].items()}
    selected = read(folder / "Schedule.json")
    check(
        selected["layout"] == "M6"
        and selected["selected"] == "Inverted"
        and selected["nominal"] == COMMON
        and selected["model_sha256"] == report["model_sha256"]
        and len(set(state["scope"]["active_fvd_tags"])) == 40
        and set(state["scope"]["active_fvd_tags"])
        == {e["tag"] for e in selected["links"]},
        "Unexpected schedule",
    )
    checks = transfer(
        folder, nodes, raw["elements"], state["scope"]["physical_supports"]
    )
    result = {
        "schedule_sha256": schedule,
        "capture_sha256": capture,
        "sensitivity_sha256": sha(root / "Sensitivity/Report.json"),
        "model_sha256": report["model_sha256"],
        "preload_factors": report["gravity_factors"],
        "reference_shear_fraction": REFERENCE_SHEAR_FRACTION,
        "transfer": checks,
        "static": static(folder, nodes),
        "history": reduced(root, schedule),
        "scope": [
            (
                "39 checks seismic preload only. Fixed nodes include partially fixed masters. "
                "Only the separate base cut uses the model's 32-support operators."
            ),
            (
                "40 load reference on the transformed mass matrix about the existing tangent. "
                "The unmodified launcher sees zero master-node masses. No modifier trial applied."
            ),
            (
                "41 incremental stiffness in kN/m under two diagnostic load distributions. "
                "The distributed case also loads independent wall translations."
            ),
            (
                "42 uses reduced M6 histories, opposing projected base reaction and roof motion. "
                "Dynamic secants include higher modes and damping. No damage inference."
            ),
            "43 brace-layout overrides were left inactive to preserve the inverted V.",
        ],
        "engineering_acceptance": "NOT_VERIFIED",
    }
    return result


if __name__ == "__main__":
    home = Path.cwd()
    data = audit(home)
    target = home / nodal_phases.ROOT / "Stiffness_review.json"
    with NamedTemporaryFile("w", encoding="utf8", dir=target.parent, delete=False) as f:
        json.dump(data, f, allow_nan=False, indent=2)
    Path(f.name).replace(target)
    print(target)
