"""Elastic shear of the 100 coupling beams of one trial model with 96 modes. The nonlinear hinges need it.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_demand.py <trial folder> [M0 M1 ...]

The settings are those of the present M5 building. An existing result is checked and kept.
[REF NBC105-2025 4.1 and 7, printed pp. 22-24 and 40-41; docs/source/components/model/lintel_demand_opensees.py.md; README.md beside this file]
"""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

MODES = 96
DAMPERS = {"M2": 20, "M4": 20, "M6": 40}
SPECTRUM = dict(limit_state="ULS", soil="C", Z=.35, I=1., rmu=3.5, omegau=1.4, omegas=1.2, damping=.05)
SWITCHES = dict(OPENSEES_SUPPORT_CASE="PHYSICAL_32", OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED", OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE",
                OPENSEES_LINTEL_HINGE_STIFFNESS="20", OPENSEES_LINTEL_HINGE_PINCHING="TESTED", OPENSEES_LINTEL_FY_MPA="550", OPENSEES_LINTEL_BEAM_HINGE="TBI")
THREADS = "OMP_NUM_THREADS OPENBLAS_NUM_THREADS MKL_NUM_THREADS NUMEXPR_NUM_THREADS".split()


def settle(engine):
    """One thread, the lowest priority and only the switches of this project. Imports come from the frozen engine of the trial."""
    import psutil

    for key in [k for k in os.environ if k.startswith("OPENSEES_")]:
        del os.environ[key]
    os.environ.update(SWITCHES, MKL_THREADING_LAYER="SEQUENTIAL", **{k: "1" for k in THREADS})
    psutil.Process().nice(getattr(psutil, "IDLE_PRIORITY_CLASS", 19))
    sys.path.insert(0, str(engine))


def solve(root, layout="M5"):
    """The demand file of one layout of the trial in ``root``."""
    import psutil

    case, engine = root / "Cases" / layout, root / "Engine"
    settle(engine)
    from components.model.lintel_beam_hinge import model_identity, validate_modal_demand
    from components.model.lintel_demand_opensees import run_lintel_demand

    identity = model_identity(case)
    model, config = identity["model_data_sha256"], identity["model_config_sha256"]
    built = json.loads((root / ("Built.json" if layout == "M5" else f"Built_{layout}.json")).read_bytes())
    assert (built["model_sha256"], built["config_sha256"]) == (model, config), "The model changed after it was built."
    target = case / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand" / f"ULS_TBI_{model[:12]}_{config[:12]}.json"
    check = lambda d: validate_modal_demand(d, model_dir=case, basis="TBI", limit_state="ULS", support_case="PHYSICAL_32", mass_policy="SOURCE_DISTRIBUTED")
    if not target.is_file():
        assert psutil.virtual_memory().available > 6 * 2**30 and shutil.disk_usage(root).free > 25 * 2**30, "Too little free memory or disk space."
        with tempfile.TemporaryDirectory(dir=root) as scratch:
            result = run_lintel_demand(case, SPECTRUM, basis="TBI", nmodes=MODES, axes=("X", "Y"), scratch_dir=scratch)
        check(result)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(result, f, sort_keys=True, indent=2, allow_nan=False)
            f.write("\n")
    result = json.loads(target.read_bytes())
    check(result)
    mass = result["effective_modal_mass_ratio"]
    assert result["nmodes"] == result["modal_static_solves"] == MODES and min(mass["X"], mass["Y"]) >= .9 and len(result["lintels"]) == 100
    assert result["spectrum_config"] == SPECTRUM and len(result["damper_hosts"]["frames"]) == DAMPERS.get(layout, 0)
    print(json.dumps(dict(layout=layout, file=target.name, modes=MODES, mass=mass, largest_shear_kN=max(r["vu_kN"] for r in result["lintels"]))), flush=True)
    return target


if __name__ == "__main__":
    for name in sys.argv[2:] or ["M5"]:
        solve(Path(sys.argv[1]).resolve(), name)
