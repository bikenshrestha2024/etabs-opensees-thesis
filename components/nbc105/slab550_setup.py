"""Join load, section and connection evidence without starting a solver.
[REF docs/validation/FLOOR_TRANSFER.md]
"""

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

STUDY = "Common550_CHS406x20_P36"
MODEL = "OpenSees_Complete_Model_Data_V118.json"
CONFIG = "OpenSees_Complete_Model_Config_V118.json"
ASSEMBLY = "OpenSees_Runtime_V118/components/model/assembly.py"
REPORT = "Slab_Transfer_550"
# (CHS at 13, FVD at 13, CHS at 25, FVD at 25).
PLAN = {
    "M0": (0, 0, 0, 0),
    "M1": (20, 0, 0, 0),
    "M2": (0, 20, 0, 0),
    "M3": (56, 0, 0, 0),
    "M4": (36, 20, 0, 0),
    "M5": (56, 0, 56, 0),
    "M6": (36, 20, 36, 20),
}


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load(path):
    return json.loads(path.read_bytes())


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


_TRIAL = Path(__file__).resolve().parents[2] / "docs/validation/20261227_JOINTS_AND_PILOT"
REVIEW_TITLE = "Connections & Northridge"


def preferred_event(study):
    """Set the initial pair only. [REF docs/source/components/nbc105/slab550_setup.py.md]"""
    return "Northridge" if Path(study).name == STUDY else "Kobe"


def trial_review(study, layout=None, model_sha=None):
    """Bind the comparison to the seven most recent assemblies and common bars.
    [REF docs/source/components/nbc105/slab550_setup.py.md]
    """
    root = Path(study)
    _check(root.name == STUDY, "Select the current M45 P36 study.")
    info = _load(_TRIAL / "source.json")
    page = _TRIAL / "index.html"
    digest = hashlib.sha256(page.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    _check(digest == info["html"], "Changed trial report. Refresh the review.")
    _check(set(info["models"]) == set(PLAN), "Incomplete design ledger.")
    if layout is not None:
        _check(layout in PLAN and info["models"][layout][0] == model_sha,
               "The loaded project differs from this trial.")
    for name in PLAN:
        case = root / name
        folder = case / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN"
        latest = max(folder.glob("*/Reinforcement_Design.json"), default=None)
        _check(latest and latest.parent.name == info["schedule"] and
               [_hash(case / MODEL), _hash(case / CONFIG), _hash(latest)] == info["models"][name],
               f"{name} has a different model, configuration or schedule. Refresh the joint review.")
    return page


def show_trial(study, layout=None, model_sha=None):
    """Show the verified review locally without starting an analysis.
    [REF docs/source/components/nbc105/slab550_setup.py.md]
    """
    import webbrowser
    if not webbrowser.open(trial_review(study, layout, model_sha).as_uri()):
        raise OSError("The local review could not be opened.")


def review_note(folder, model_sha):
    """Warn on stale review and prevent old net-wall results from being attached to P36.
    [REF docs/validation/FLOOR_TRANSFER.md]
    """
    folder = Path(folder)
    if folder.parent.name == STUDY:
        path = folder.parent.parent / REPORT / "Setup.json"
        current = path.parent / "Corrected/Sections.json"
        if current.is_file():
            path = current
        if not path.exists():
            return "P36 model setup pending. Check the matching floor and wall audits."
        review = _load(path)
        found = review["layouts"].get(folder.name)
        if (
            not found
            or found["model_sha256"] != model_sha
            or (
                found["config_sha256"] != _hash(folder / CONFIG)
                or found["assembly_sha256"] != _hash(folder / ASSEMBLY)
            )
        ):
            return "Updated P36 assembly. Rebuild the model setup checks before using previous results."
        if review.get("state") == "HOLD":
            return (review["note"] + " " + found.get("schedule", "")).strip()
    path = folder.parent / "SlabReview.json"
    if path.is_file():
        review = _load(path)
        if (
            review.get("state") == "HOLD"
            and review["model_sha256"].get(folder.name) == model_sha
        ):
            return review["note"]


def _apexes(name, nodes, legs, omitted):
    """Check the proposed map. Activation must still be observed in the transient domain."""
    pairs = set()
    apexes = defaultdict(list)
    _check(
        len(legs) == len(omitted) and {str(e["source_frame"]) for e in legs} == omitted,
        name + " host IDs",
    )
    for leg in legs:
        i, j = leg["node_i"], leg["node_j"]
        a, b = nodes[str(i)], nodes[str(j)]
        pair = frozenset([i, j])
        _check(pair not in pairs and i != j, name + " duplicate FVD")
        pairs.add(pair)
        p = leg["parameters"]
        _check(
            p["Cd"] == 5200
            and p["alpha"] == 0.4
            and math.isclose(p["K"], 362478.46104403114),
            name + " FVD properties",
        )
        _check(
            math.isclose(b[2] - a[2], 3.8)
            and math.isclose(b[2], leg["storey"] * 3.8)
            and math.isclose(math.dist(a[:2], b[:2]), 3.0),
            name + " FVD span",
        )
        apexes[j].append(a)
    for tag, base in apexes.items():
        _check(
            len(base) == 2
            and all(
                abs(sum(pt[k] for pt in base) - 2 * nodes[str(tag)][k]) < 1e-6
                for k in range(2)
            ),
            name + " FVD apex",
        )
    return len(apexes)


def _topology(name, folder, receipt):
    data = _load(folder / MODEL)
    report = receipt["report"]
    nodes = data["nodes"]
    labels = Counter(
        e["properties"]["section"] for e in data["frames"] if e["category"] != "BRACE"
    )
    _check(
        labels == {"Col 1100*1100": 300, "Col 1250*1250": 150, "Beam 550*1000": 3300},
        name + " main frame",
    )
    _check(
        len(set(report["lintel_hinge_tags"].values()))
        == len(report["lintel_hinge_tags"])
        == 100,
        name + " couplers",
    )
    floor = [e for e in data["shells"] if e["category"] == "FLOOR"]
    _check(
        len(floor) == 7000 and all(e["properties"]["thickness"] == 0.14 for e in floor),
        name + " slab",
    )
    steel, hosts = "406.4*20 CHS", "400*400*20 SHS"
    br = [e for e in data["frames"] if e["category"] == "BRACE"]
    groups = Counter(
        (
            round(max(nodes[str(t)][2] for t in e["nodes"]) / 3.8),
            e["properties"]["section"],
        )
        for e in br
    )
    actual = tuple(groups[k, j] for k in (13, 25) for j in (steel, hosts))
    _check(actual == PLAN[name] and sum(actual) == len(br), name + " outrigger levels")
    omitted = {str(e["object"]) for e in br if e["properties"]["section"] == hosts}
    _check(
        omitted == set(report["damper_hosts"]["frames"]),
        name + " parallel SHS stiffness",
    )
    proposals = []
    if omitted:
        path = (
            folder
            / "09_SOFTWARE_DIAGNOSTICS"
            / "OpenSees_Studio"
            / receipt[MODEL]
            / "Inverted_V_Review.json"
        )
        a = _load(path)
        _check(
            a["identity"]["model_sha256"] == receipt[MODEL]
            and a["identity"]["config_sha256"] == receipt[CONFIG],
            name + " FVD export changed",
        )
        proposals = a["proposed"]
        _check(
            Counter(e["storey"] for e in proposals)
            == Counter({13: actual[1], 25: actual[3]}),
            name + " FVD floors",
        )
    n = _apexes(name, nodes, proposals, omitted)
    return {
        "chs13": actual[0],
        "legs13": actual[1],
        "chs25": actual[2],
        "legs25": actual[3],
        "proposed_apexes": n,
        "couplers": 100,
        "beam_segments": 3300,
        "columns": 450,
        "floor_panels": 7000,
        "volume_policy": data["joint_volume_weight_audit"]["policy"],
    }


def wall_target(gross, plate, ec, crack):
    """Section targets for two symmetric RC leaves about a central plate, unit width.
    [REF docs/validation/SLAB550_WALL_CHECK.md]
    """
    _check(0 <= plate < gross and 0 < crack <= 1 and ec > 0, "invalid centred wall")
    net = gross - plate
    inertia = (gross**3 - plate**3) / 12
    equiv = math.sqrt(12 * inertia / net)
    return {
        "physical_depth_m": gross,
        "steel_centre_thickness_m": plate,
        "net_rc_m": net,
        "net_rc_I_m4_per_m": inertia,
        "rc_Et_kN_per_m": ec * crack * net,
        "rc_EI_kNm2_per_m": ec * crack * inertia,
        "linear_concrete_h_eq_m": equiv,
        "linear_concrete_E_eq_kPa": ec * crack * net / equiv,
        "nominal_area_ratio_gross_to_net": gross / net,
    }


def check_schedule(rows):
    """Validate the 225 plated pier assignments, including actual net depth and force ratios.
    [REF docs/validation/SLAB550_WALL_CHECK.md]
    """
    from components.nbc105.slab550_wall_check import _share

    expected = _share(0.564, 0.5)
    _check(
        len(rows) == 225 and len({r["pier"] for r in rows}) == 225,
        "P36 requires exactly one assignment to each pier",
    )
    for row in rows:
        _check(
            all(
                math.isclose(float(row.get(k) or 0), v, abs_tol=1e-6)
                for k, v in (
                    ("plate_mm", 36.0),
                    ("thickness_mm", 600.0),
                    ("net_mm", 564.0),
                    ("fck_MPa", 45.0),
                )
            ),
            "P36 requires matching 600 mm M45 wall, 36 mm plate and 564 mm concrete. Regenerate the reinforcement.",
        )
        _check(
            all(
                math.isclose(
                    float(row.get("plate_share", {}).get(key, -1)), v, rel_tol=1e-6
                )
                for key, v in expected.items()
            ),
            "P36 reinforcement demand uses stale steel/RC force ratios",
        )


def current_sections(root, audit):
    """Inspect replacement sections independently of the archived response snapshots.
    [REF docs/validation/FLOOR_TRANSFER.md]
    """
    from components.nbc105.slab550_wall_check import RUNTIME, WALL

    check = _rows(audit / "WallCheck/WallCheck.csv")
    _check(
        len(check) == 7 and {r["layout"] for r in check} == set(PLAN),
        "incomplete section evidence",
    )
    result = {}
    for row in check:
        name = row["layout"]
        folder = root / name
        for rel, field in [
            (MODEL, "model_sha256"),
            (CONFIG, "config_sha256"),
            (ASSEMBLY, "assembly_sha256"),
            (Path(RUNTIME) / WALL, "plate_code_sha256"),
        ]:
            _check(
                row[field] == _hash(folder / rel),
                f"{name} section inputs changed: {rel}",
            )
        _check(row["mass_status"] == "NET_ONCE", "check displaced concrete mass")
        for state, crack in [("ULS", 0.5), ("SLS", 0.7)]:
            target = wall_target(0.6, 0.036, 33541020.0, crack)
            _check(
                int(row[state + "_panels"]) == 3400
                and row[state + "_section_status"] == "NET_ONCE"
                and math.isclose(
                    float(row[state + "_E_kPa"]), target["linear_concrete_E_eq_kPa"]
                )
                and math.isclose(
                    float(row[state + "_h_m"]), target["linear_concrete_h_eq_m"]
                ),
                name + " wall stiffness",
            )
        rec = {
            k: row[k]
            for k in (
                "model_sha256",
                "config_sha256",
                "assembly_sha256",
                "plate_code_sha256",
                "mass_status",
                "ULS_section_status",
                "SLS_section_status",
                "wall_ledger_kN",
            )
        }
        designs = sorted(
            (folder / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN").glob(
                "*/Reinforcement_Design.json"
            ),
            reverse=True,
        )
        rec["schedule"] = "Missing model-matched design"
        for design in designs:
            data = _load(design)
            if data["model_sha256"] != row["model_sha256"]:
                continue
            rec["design"] = design.parent.name
            rec["design_sha256"] = _hash(design)
            try:
                check_schedule(data["walls"])
                rec["schedule"] = "Net section fields verified only"
            except ValueError as error:
                rec["schedule"] = str(error)
            break
        result[name] = rec
    _check(
        len({r["assembly_sha256"] for r in result.values()}) == 1
        and len({r["plate_code_sha256"] for r in result.values()}) == 1,
        "mixed section runtimes",
    )
    return {
        "state": "HOLD",
        "layouts": result,
        "targets_only": {
            state: wall_target(0.6, 0.036, 33541020.0, factor)
            for state, factor in [("ULS", 0.5), ("SLS", 0.7)]
        },
        "note": "Wall mass and elastic sections verified. Check matching actions, mesh, bar and device evidence before production.",
    }


def collect(root, out):
    """Read all seven exports and the independent QA tables. Never issues a release.
    [REF docs/validation/FLOOR_TRANSFER.md]
    """
    walls = {e["layout"]: e for e in _rows(out / "WallCheck/WallCheck.csv")}
    loads = {e["layout"]: e for e in _rows(out / "LoadAudit/Summary.csv")}
    transfers = _rows(out / "Path/Transfers.csv")
    result = {}
    for name in PLAN:
        folder = root / name
        w = walls[name]
        ident = _load(out / "Path" / name / "Identity.json")
        _check(
            ident[MODEL]
            == w["model_sha256"]
            == loads[name]["model_sha256"]
            == _hash(folder / MODEL),
            name + " model changed",
        )
        _check(
            ident[CONFIG] == w["config_sha256"] == _hash(folder / CONFIG),
            name + " config changed",
        )
        _check(
            ident["assembly.py"] == w["assembly_sha256"] == _hash(folder / ASSEMBLY)
            and ident["shell_actions.py"]
            == _hash(
                folder / "OpenSees_Runtime_V118/components/shared/shell_actions.py"
            )
            and w["plate_code_sha256"]
            == _hash(
                folder
                / "OpenSees_Runtime_V118/components/nonlinear_time_history/wall_steel_plates.py"
            )
            and ident[name + ".csv"] == _hash(out / "Loads" / (name + ".csv")),
            name + " runtime or vectors changed",
        )
        _check(ident["floor"] == "ShellDKGQ", name + " floor")
        cases = [e for e in transfers if e["layout"] == name]
        _check(
            len(cases) == 5
            and {e["case"] for e in cases}
            == {"Combined", "Finish", "Partition", "Live", "Slab"},
            name + " load cases",
        )
        for e in cases:
            expected = (
                sum(
                    float(loads[name][k + "_kN"])
                    for k in ("slab", "finish", "partition", "live")
                )
                if e["case"] == "Combined"
                else float(loads[name][e["case"].lower() + "_kN"])
            )
            _check(
                all(
                    abs(float(e[k]) - expected) < 1.0e-5
                    for k in ("applied_kN", "reaction_kN")
                )
                and max(
                    abs(float(e[k]))
                    for k in ("free_kN", "free_kNm", "arrival_error_kN")
                )
                < 1.0e-5,
                name + " transfer",
            )
        _check(w["mass_status"] == "NET_ONCE", name + " wall weight")
        result[name] = _topology(name, folder, ident) | {
            k: w[k]
            for k in (
                "model_sha256",
                "config_sha256",
                "assembly_sha256",
                "mass_status",
                "ULS_section_status",
                "SLS_section_status",
                "plate_to_RC_ratio_status",
            )
        }
    return {
        "state": "HOLD",
        "layouts": result,
        "targets_only": {
            state: wall_target(0.6, 0.036, 33541020.0, crack)
            for state, crack in (("ULS", 0.5), ("SLS", 0.7))
        },
        "note": "Setup review. Check mesh, concrete ownership, net wall sections and nonlinear devices before production.",
        "scope": "Source and geometry checks only. No earthquake simulation or member certification.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("audit", type=Path)
    parser.add_argument(
        "--sections",
        action="store_true",
        help="Check current wall builds separately from archived gravity snapshots",
    )
    args = parser.parse_args()
    record = (
        current_sections(args.study, args.audit)
        if args.sections
        else collect(args.study, args.audit)
    )
    (args.audit / ("Sections.json" if args.sections else "Setup.json")).write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf8"
    )
    print(record["state"], record["note"])
