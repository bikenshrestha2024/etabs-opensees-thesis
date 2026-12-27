"""Read-only check before budgeting a Depth650 job as a warm start.

[REF docs/source/components/nonlinear_time_history/depth650_cache.py.md]
"""
import json
from pathlib import Path

from components.model.lintel_beam_hinge import _demand_values, lintel_objects
from components.model.lintel_demand_opensees import lintel_geometry
from components.nonlinear_time_history.damped_outrigger import HINGE_BASIS, runs_folder
from components.sections import retained_fvd
from components.ui.opensees_studio_case import load_case


# Default elastic hinge-sizing spectrum in damped_outrigger.coupling_demand.
# Its 5% damping is independent of the nonlinear transient damping.
_SPECTRUM = dict(limit_state="ULS", soil="C", Z=0.35, I=1.0, rmu=3.5, omegau=1.4, omegas=1.2, damping=0.05)


def ready(job):
    """True only for an intact, matching default-site ULS coupling demand. Never solve or repair it.

    [REF docs/source/components/nonlinear_time_history/depth650_cache.py.md]
    """
    try:
        plan = job["plan"]
        if (plan["level"], plan["reinforcement"], plan["coupling_beams"], plan["limit_state"]) != (
                "NONLINEAR_RC", "DESIGNED", "HINGE", "ULS"):
            return False
        if any(source.get(k) for source in (job, plan) for k in ("site", "linear_reference", "linear_static", "linear_mrsm")):
            return False
        case = load_case(Path(job["root"]))
        if not case.can_launch_analyses or case.model_sha256 != job["model_sha256"]:
            return False
        config = json.loads(case.config_path.read_bytes())
        scope = config["member_scope"]
        if (scope["study"] != "Depth650_4000" or scope["layout"] != job["name"]
                or config["outrigger_layout"]["variant"] != job["name"] or retained_fvd.selection(case)):
            return False
        folder = runs_folder(case.root) / "Coupling_Beam_Demand"
        path = folder / f"ULS_{HINGE_BASIS}_{case.model_sha256[:12]}_{case.config_sha256[:12]}.json"
        data = json.loads(path.read_bytes())
        if (data["spectrum_config"] != _SPECTRUM or data["model_data_sha256"] != case.model_sha256
                or data["model_config_sha256"] != case.config_sha256 or data["nmodes"] != 40):
            return False
        objects = lintel_objects()
        if len(objects) != 100 or data["geometry"] != lintel_geometry(case.payload, objects):
            return False
        # Modal rows select validate_modal_demand, including the two full on-disk hashes,
        # jamb and host assignments, gravity removal and effective mass in X and Y.
        if not all("object" in row for row in data["lintels"]):
            return False
        _demand_values(data, objects, {}, model_dir=case.root, basis=HINGE_BASIS, limit_state="ULS",
                       support_case="PHYSICAL_32", mass_policy="SOURCE_DISTRIBUTED")
        return True
    except Exception:
        # Any uncertainty means reserve the full setup budget. The runner owns diagnostics.
        return False
