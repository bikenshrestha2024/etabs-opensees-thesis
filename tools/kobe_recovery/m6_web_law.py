"""Check the M6 web and cover matrix alone. See m6_web_law.py.md."""

import argparse
import json
import os
import sys
from pathlib import Path
from unittest.mock import Mock, patch

from .m6_wall_law_calibration import AN, AP, BETA, digest, normalized_peak, verify_curve
from .m6_wall_law_trial import LAW, compress, peak

DEFAULTS = [0.6, 0.5, 2.0, 0.75]
BUILDERS = {
    "XY_02": "edge_history.py",
    "YX": "edge_history.py",
    "Load_Path/SharedPair/XY": "RevisionDriver/history.py",
}


class Tension:
    """Reflect the loaded displacement and signed responses for the compression checks."""

    def __init__(self, api):
        self.api = api

    def __getattr__(self, key):
        return getattr(self.api, key)

    def sp(self, n, j, value):
        self.api.sp(n, j, -value)

    def nodeDisp(self, n, j):
        return -self.api.nodeDisp(n, j)

    def eleForce(self, tag):
        return [-v for v in self.api.eleForce(tag)]

    def eleResponse(self, tag, key):
        return [-v for v in self.api.eleResponse(tag, key)]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def case_inputs(study):
    model = "model/OpenSees_Complete_Model_Data_V118.json"
    hashes, builders = {}, {}
    for folder, driver in BUILDERS.items():
        root = study / folder
        scope = json.loads((root / "Native_Assembly_And_Gravity.json").read_bytes())[
            "scope"
        ]
        builders[folder] = digest(study.parent / driver)
        for path in (model, "Layered_Core_Transfer.json", "Confined_Wall_Panels.json"):
            sha = digest(root / path)
            require(hashes.setdefault(path, sha) == sha, "Different wall assignments")
        require(
            scope["layout"] == "M6"
            and scope["orientation"] == root.name[:2]
            and scope["builder_sha256"] == builders[folder]
            and scope["model_sha256"] == hashes[model]
            and scope["wall_panels"] == 4250
            and scope["boundary_panels"] == 3000,
            "M6 receipt mismatch",
        )
    root = study / "YX"
    transfer = json.loads((root / "Layered_Core_Transfer.json").read_bytes())
    assigned = json.loads((root / "Confined_Wall_Panels.json").read_bytes())[
        "panel_assignments"
    ]
    require(
        transfer["wall_section"]["section_tag"] == 310000011
        and len(set(transfer["wall_tags"])) == 4250
        and len(assigned) == 3000
        and set(map(int, assigned)) <= set(transfer["wall_tags"])
        and all(p["outer_concrete_each_m"] > 0 for p in assigned.values()),
        "Unverified section counts",
    )
    walls = [
        v["properties"]
        for v in json.loads((root / model).read_bytes())["shells"]
        if v["category"] == "SHEAR WALL"
    ]
    require(all(v == walls[0] for v in walls), "Multiple source wall properties")
    return (
        walls[0],
        assigned,
        {
            "common_sha256": hashes,
            "builder_sha256": builders,
            "web_panels": 1250,
            "panels_with_two_covers": 3000,
        },
    )


def capture(confined, props, assigned):
    """Call the original web factory and verify that the same wrapper is used at each boundary face."""
    layer = confined.trial
    peer = layer.core.peer_single_source()
    source = peer["wall_concrete"]
    recorder = Mock()
    with patch.object(layer, "ops", recorder):
        layer.core._define_layered_wall(layer.LayeredSectionTags(), props, peer)
    first, wrapper, *_ = recorder.nDMaterial.call_args_list
    card = list(first.args[2:])
    require(
        first.args[:2] == (LAW, 310000011)
        and card
        == [
            1000 * source["Ec"],
            props["nu"],
            1000 * abs(source["ft"]),
            1000 * abs(source["fpcc"]),
        ]
        and wrapper.args[:3] == ("PlateFromPlaneStress", 310000012, 310000011),
        "Web command mismatch",
    )
    tags = recorder.section.call_args.args[3::2]
    require(tags[::3] == (310000012,) * 3, "Unexpected web concrete layers")
    # Reconstruct the unit covered width for one archived fully covered panel.
    item = next(
        v for v in assigned.values() if v["covered_panel_width_fraction"] == 1.0
    )
    cage = {
        "confined_fcc_mpa": item["confined_peak_mpa"],
        "confined_eps_cc": item["confined_peak_strain"],
        "core_area_fraction": item["effective_core_depth_m"] / props["thickness"],
    }
    zone = {
        "source_object": item["source_wall"],
        "boundary_intervals_m": [(0.0, 1.0)],
        "width_m": 1.0,
    }
    confined.section(recorder, item["section_tag"], props, cage, zone, peer)
    covers = recorder.section.call_args.args[3::2]
    require(
        covers[0] == covers[-1] == 310000012 and covers[3] == item["section_tag"] + 1,
        "Cover linkage mismatch",
    )
    return (
        card,
        source,
        {
            "url": peer["source"],
            "specimen": peer["specimen"],
            "locator": peer["rows"][0]["locator"],
            "web_concrete_tag": 310000011,
            "plate_tag": 310000012,
            "factories_sha256": {
                Path(m.__file__).name: digest(Path(m.__file__))
                for m in (layer.core, layer, confined)
            },
        },
    )


def runs(api, card, source, fitted):
    rows = []
    for mode in ("compression", "tension"):
        tension = mode == "tension"
        target = abs(source["ft" if tension else "fpcc"])
        strain = abs(source["et" if tension else "epcc"])
        factor = 1 if fitted or tension else 3
        solver = Tension(api) if tension else api
        refinements = (
            (1000, 2000, 500, 4000) if fitted and not tension else (1000, 2000)
        )
        for steps in refinements:
            for axis, name in enumerate("XY"):
                curve, error = compress(
                    solver, card, axis, factor * strain, factor * steps
                )
                if not fitted and axis == 0 and steps == 1000:
                    explicit, _ = compress(
                        solver, card + DEFAULTS, axis, factor * strain, factor * steps
                    )
                    require(curve == explicit, "Unexpected native defaults")
                result = (
                    verify_curve(curve, steps, target, strain, card[0])
                    if fitted and not tension
                    else peak(curve, steps, target, strain)
                )
                rows.append(
                    {
                        "mode": mode,
                        "axis": name,
                        "steps_to_target": steps,
                        "target_mpa": target,
                        "target_strain": strain,
                        "max_discrepancy_unit_quad": error,
                        **result,
                    }
                )
    return rows


def fit_web(card, eps):
    """Hold An and Ap fixed. Match the normalized peak and its abscissa with fc and beta."""
    bn = 1.2
    strength, reference = normalized_peak(bn)
    threshold = card[3] / strength
    strain_ratio = card[0] * eps / threshold
    require(strain_ratio > 1.0, "No hardening interval")
    beta = 1 - (reference - 1) * (1 - BETA) / (strain_ratio - 1)
    require(0 < beta < 1, "Inadmissible beta")
    return [*card[:3], threshold, beta, AP, AN, bn]


def main(study):
    import psutil

    proc = psutil.Process()
    proc.cpu_affinity([proc.cpu_affinity()[-1]])
    proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[name] = "1"
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    require(psutil.virtual_memory().available > 1.5 * 2**30, "Low memory")
    sys.path.insert(
        1, str(Path(__file__).resolve().parents[3] / "outputs/Export5_RC_Detailing")
    )
    import openseespy.opensees as api
    import Run_Export5_Confined_Layered_Wall as confined

    out = study / "Load_Path/Law"
    out.mkdir(exist_ok=True)
    files = [out / "Web.json", out / "WebFit.json"]
    require(not any(p.exists() for p in files), "Existing web coupon receipts")
    props, assigned, trace = case_inputs(study)
    card, source, record = capture(confined, props, assigned)
    candidate = fit_web(card, abs(source["epcc"]))
    reports = []
    for fitted, args in ((False, card), (True, candidate)):
        rows = runs(api, args, source, fitted)
        receipt = {
            "material": LAW,
            "args": args,
            "defaults": DEFAULTS,
            "version": api.version(),
            "source": record,
            "source_web_mpa": source,
            "cases": trace,
            "runs": rows,
            "scope": "Unconfined matrix only, monotonic free-lateral tests. Compression magnitudes positive.",
            "variant": "compression peak fit only"
            if fitted
            else "reconstructed production web and cover",
        }
        reports.append(json.dumps(receipt, indent=2, allow_nan=False))
        print(args, rows[2], rows[-2])
    for path, text in zip(files, reports, strict=True):
        with path.open("x", encoding="utf8") as f:
            f.write(text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    main(parser.parse_args().study.resolve())
