"""M6 shared-node header trial, 96 replacement modes and coupled Maxwell checks.

[REF m6_modes.py, m6_screen.py, m6_checks.py] Private prepared runtime only.
No modification of the source model, existing runs or analysis settings in other processes.
"""

import csv
import hashlib
import io
import json
import math
import os
import re
import sys
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path

HOME = Path(__file__).resolve().parent
CASE = HOME / "M6_Edge_Kobe"
GRAVITY = CASE / "Load_Path/SharedGravity/M6"
DEST = CASE / "Load_Path/SharedSizing"
MAP = "OpenSees_Complete_Element_Map_V118.json"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def check_headers(hinges, interpolated, types, matches):
    require(
        (
            hinges,
            interpolated,
            types.get("ASDEmbeddedNodeElement", 0),
            types.get("ElasticTimoshenkoBeam3d"),
            types.get("ZeroLength"),
            matches,
        )
        == (100, 0, 0, 200, 100, True),
        "Expected shared-only header map with two beam halves and one hinge per opening",
    )


def verify_pair(row, cd, coarse):
    fine = float(row["force_kN"])
    require(
        float(row["Cd"]) == cd
        and float(row["dt_s"]) == 0.00125
        and all(math.isfinite(x) and x >= 0 for x in (coarse, fine)),
        "Coefficient, step or force",
    )
    ratio = abs(coarse - fine) / max(fine, 1.0)
    require(0 <= ratio <= 0.005, "Peak force difference exceeds 0.5 percent")
    return ratio


def evidence():
    """Bind the source by its five saved load cases, including the actual element map."""
    audit = read(GRAVITY / "Verified.json")
    require(
        (
            audit["layout"],
            audit["header_attachment"],
            audit["devices"],
            audit["supports"],
            audit["mapped"],
        )
        == ("M6", "SHARED_NODES", 40, 32, 23)
        and not (GRAVITY / "Failure.txt").exists(),
        "Gravity identity",
    )
    require(
        set(audit["states"]) == {"Self", "Full", "Seismic", "Edge", "Slab"},
        "Five-state gravity receipt",
    )
    for name, expected in audit["artifacts"].items():
        path = (GRAVITY / name).resolve()
        require(
            path.is_relative_to(GRAVITY) and digest(path) == expected, f"Changed {name}"
        )
    for name, row in audit["states"].items():
        require(
            read(GRAVITY / f"{name}.json") == row
            and abs(row["applied_kN"] - row["reaction_kN"]) < 1e-4
            and row["max_device_kN"] == 0,
            f"Gravity state {name}",
        )
    require(
        digest(HOME / "Layouts/M6/OpenSees_Complete_Model_Data_V118.json")
        == audit["parent_sha256"],
        "Parent geometry mismatch",
    )
    return audit


class SharedModel:
    """Supply the private modes and screen adapters with a case-local configuration."""

    FRACTIONS = None

    def __init__(self, modal, audit, motion=False):
        self.modal = modal
        self.audit = audit
        self.folder = CASE / "Layouts/M6" if motion else GRAVITY / "model"

    def __getattr__(self, name):
        return getattr(self.modal, name)

    def edge_case(self, layout):
        case = self.modal.load_case(self.folder)
        require(
            layout == "M6"
            and self.audit["model_sha256"] == case.model_sha256
            and self.audit["config_sha256"] == case.config_sha256
            and set(map(int, case.payload["supports"]))
            == set(self.modal.PROJECT_PRIMARY_32)
            and len(case.payload["diaphragms"]) == 25,
            "Case mismatch",
        )
        return case

    def build_complete_model(self, folder, **kwargs):
        require(
            folder == DEST / "model"
            and kwargs["lintel_top_edge_fractions"] is None
            and kwargs["mode"] == "elastic"
            and kwargs["first_order"] is False,
            "Expected gravity-loaded replacement domain",
        )
        result = self.modal.build_complete_model(folder, **kwargs)
        op = self.modal.ops
        self.types = Counter(op.eleType(t) for t in op.getEleTags())
        check_headers(
            len(result["lintel_hinge_tags"]),
            len(result["lintel_top_edge_tags"]),
            self.types,
            digest(folder / MAP) == self.audit["artifacts"]["model/" + MAP],
        )
        mapping = read(folder / MAP)
        for obj, hinge in result["lintel_hinge_tags"].items():
            members = mapping[f"AREA:{obj}"]
            require(
                hinge in members
                and Counter(op.eleType(t) for t in members)
                == {"ElasticTimoshenkoBeam3d": 2, "ElasticBeam3d": 6, "ZeroLength": 1},
                f"Unexpected connection at opening {obj}",
            )
        require(
            abs(result["applied_vertical_load_kN"] - self.audit["seismic_preload_kN"])
            < 1e-4,
            "Seismic preload mismatch",
        )
        return result


def modes(audit):
    import edge_modes

    require(not DEST.exists(), "Preserve the previous SharedSizing output")
    original = edge_modes.m
    local = SharedModel(original, audit)
    log = io.StringIO()
    print(
        "Building shared-node model and extracting 96 gravity-loaded replacement modes",
        flush=True,
    )
    edge_modes.m = local
    try:
        with redirect_stdout(log):
            edge_modes.run(DEST)
    finally:
        edge_modes.m = original
        if DEST.is_dir():
            (DEST / "Modes.log").write_text(log.getvalue(), encoding="utf-8")
        print(log.getvalue(), flush=True)
    residual = float(
        re.search(r"max relative residual=([0-9.eE+-]+)", log.getvalue())[1]
    )
    expected = sum(local.types.values()) - 40
    require(
        f"elements={expected}\n" in log.getvalue(),
        "Check removal of the 40 original diagonals",
    )
    gravity = read(DEST / "Gravity.json")
    require(
        residual <= 1e-5
        and gravity["gravity_frozen"]
        and abs(gravity["support_vertical_reaction_kN"] - audit["seismic_preload_kN"])
        < 1e-4
        and digest(DEST / "Base_Transfer.json")
        == audit["artifacts"]["Base_Transfer.json"],
        "Eigen residual, transfer or gravity mismatch",
    )
    plan = read(DEST / "Plan.json")
    links = read(GRAVITY / "Devices.json")["links"]
    require(
        [(r["tag"], r["node_i"], r["node_j"]) for r in links]
        == [(r["tag"], *r["nodes"]) for r in plan["links"]],
        "Different host layout",
    )
    with edge_modes.np.load(DEST / "Modes.npz") as data:
        require(
            data["axial"].shape == (40, 96)
            and data["stories"].shape == (25, 96, 3)
            and all(edge_modes.np.all(edge_modes.np.isfinite(data[k])) for k in data),
            "Modal arrays",
        )
        original.atomic_json(
            DEST / "Basis.json",
            {
                "source": digest(GRAVITY / "Verified.json"),
                "header_attachment": audit["header_attachment"],
                "before_host_removal": dict(local.types),
                "removed_hosts": 40,
                "elements_at_eigen": expected,
                "modes": 96,
                "T1_s": float(data["periods"][0]),
                "modal_mass_pct": data["pct"].tolist(),
                "max_relative_residual": residual,
                "driver": digest(Path(edge_modes.__file__)),
                "revision": digest(Path(__file__)),
                "artifacts": {
                    name: digest(DEST / name)
                    for name in [
                        "Gravity.json",
                        "Plan.json",
                        "Modes.npz",
                        "Base_Transfer.json",
                        "model/" + MAP,
                    ]
                },
            },
        )


def screen(audit):
    import edge_screen
    from m6_checks import screen_group, selected

    m = edge_screen.m
    basis = read(DEST / "Basis.json")
    require(
        basis["source"] == digest(GRAVITY / "Verified.json")
        and basis["revision"] == digest(Path(__file__))
        and all(digest(DEST / name) == h for name, h in basis["artifacts"].items()),
        "Modal basis changed",
    )
    require(
        all(not (DEST / k).exists() for k in ("Selected", "Baseline")),
        "Existing screen",
    )
    model = SharedModel(m, audit, motion=True)
    case = model.edge_case("M6")
    (motion,) = [
        r for r in edge_screen.linked_gui_pairs(case) if r["pair_id"] == "Kobe"
    ]
    pair, components, steps = edge_screen._trial_motion(
        Path(motion["x_path"]), Path(motion["y_path"]), 40.94, "XY"
    )
    require(
        steps == 4094
        and pair["opensees_path_unit_factor"] == 9.81
        and pair["additional_spectral_scale"] == 1,
        "Motion, units or factor",
    )
    record = {
        name: (0.01, edge_screen.np.array(v) * 9.81)
        for name, v in zip("AB", components, strict=True)
    }
    plan = read(DEST / "Plan.json")
    require(
        plan["model_sha256"] == case.model_sha256
        and plan["workbook_sha256"] == digest(m.BOOK)
        and all(
            digest(case.root / name) == sha
            for name, sha in plan["source_sha256"].items()
        ),
        "Model or workbook changed",
    )
    edge_screen.m = model
    try:
        for revised in (True, False):
            edge_screen.screen(DEST, revised)
    finally:
        edge_screen.m = m
    import run_coupled_sizing as solver

    selection = selected(DEST, plan, digest)
    result = {
        "basis": digest(DEST / "Basis.json"),
        "motion": [motion[k + "_sha256"] for k in "xy"],
        "duration_s": 40.94,
        "scope": "Reduced Maxwell model only",
        "driver": digest(Path(edge_screen.__file__)),
        "revision": digest(Path(__file__)),
        "cases": {},
    }
    with edge_screen.np.load(DEST / "Modes.npz") as data:
        modal = dict(data)
    links = plan["links"]
    params = [plan["groups"][l["group"]] for l in links]
    stiffness = [p["K"] for p in params]
    checks = []
    for schedule in ("Selected", "Baseline"):
        file = DEST / schedule / "Link_Screen.csv"
        with file.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        saved = read(DEST / schedule / "Sizing.json")
        require(
            len(rows) == 240
            and saved["links"] == digest(file)
            and saved["method"] == digest(Path(solver.__file__))
            and saved["basis"] == selection["basis"]
            and saved["model"] == case.model_sha256,
            "Screen identity",
        )
        groups = {
            g: screen_group(
                p,
                [r for r in rows if r["group"] == g],
                5471 if schedule == "Selected" else p["Cd"],
            )
            for g, p in plan["groups"].items()
        }
        require(groups == saved["groups"], "Envelope differs from trial rows")
        worst = 0.0
        for axis in ("XY", "YX"):
            for scale in (0.85, 1.0, 1.15):
                coefficients = [
                    scale * (5471 if schedule == "Selected" else p["Cd"])
                    for p in params
                ]
                coarse = solver.history(
                    modal, record, axis, stiffness, coefficients, True, step=0.0025
                )
                require(
                    coarse["duration"] == 40.94 and coarse["dt_internal"] == 0.0025,
                    "Coarse integration",
                )
                trial = {
                    int(r["tag"]): r
                    for r in rows
                    if r["direction"] == axis and float(r["coefficient_scale"]) == scale
                }
                require(len(trial) == 40, "Incomplete link set")
                for i, l in enumerate(links):
                    row = trial[l["tag"]]
                    value = float(coarse["force"][i])
                    ratio = verify_pair(row, coefficients[i], value)
                    require(
                        row["group"] == l["group"]
                        and float(row["stiffness"]) == stiffness[i]
                        and float(row["alpha"]) == 0.4,
                        "Link parameters",
                    )
                    checks.append(
                        {
                            "schedule": schedule,
                            "orientation": axis,
                            "scale": scale,
                            "tag": l["tag"],
                            "Cd": coefficients[i],
                            "coarse_kN": value,
                            "fine_kN": row["force_kN"],
                            "relative_error": ratio,
                        }
                    )
                peak = max(r["relative_error"] for r in checks[-40:])
                require(
                    all(
                        abs(float(r["max_step_force_diff_ratio"]) - peak) < 1e-10
                        for r in trial.values()
                    ),
                    "Stored force step comparison mismatch",
                )
                worst = max(worst, peak)
        require(abs(worst - saved["max_step_force_diff_ratio"]) < 1e-10, "Step summary")
        result["cases"][schedule] = {
            "groups": groups,
            "max_relative_step_error": worst,
            "screen": digest(DEST / schedule / "Sizing.json"),
        }
    table = DEST / "Step_Check.csv"
    with table.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(checks[0]))
        writer.writeheader()
        writer.writerows(checks)
    result["checks"] = digest(table)
    m.atomic_json(DEST / "Comparison.json", result)


if __name__ == "__main__":
    (stage,) = sys.argv[1:]
    require(
        stage in ("verify", "modes", "screen") and not sys.flags.optimize,
        "Use verify, modes or screen",
    )
    repo = HOME.parents[3] / "edge-gravity-main"
    require(
        (HOME / "edge_modes.py").is_file() and (repo / "components").is_dir(),
        "Stage the adapter in the prepared One_Metre study",
    )
    os.environ.update(
        KOBE_REVIEW_WORKER="1",
        KOBE_WORKER_REPO=str(repo),
        NUMBA_NUM_THREADS="1",
        NUMBA_CACHE_DIR=str(DEST / "numba_cache"),
        NUMEXPR_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_THREADING_LAYER="SEQUENTIAL",
    )
    source = evidence()
    print("Verified shared header source", source["model_sha256"], flush=True)
    if stage != "verify":
        import psutil

        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
        print("Available GiB", psutil.virtual_memory().available / 2**30, flush=True)
    if stage == "modes":
        modes(source)
    if stage == "screen":
        screen(source)
