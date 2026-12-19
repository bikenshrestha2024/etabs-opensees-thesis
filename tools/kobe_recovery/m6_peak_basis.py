"""Bind the M6 compression-peak sensitivity run to independent material and cut tests."""

import csv
import hashlib
import json
import math
from pathlib import Path
from shutil import copy2, copytree


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def check(ok, message):
    if not ok:
        raise ValueError(message)


def check_peaks(fit, web, panels):
    """Check every card, both axes and both compression resolutions."""
    groups = {
        (p["confined_peak_mpa"], p["confined_peak_strain"]) for p in panels.values()
    }
    check(len(groups) == 7 and len(panels) == 3000, "M6 concrete targets")
    cards = fit["by_section_tag"]
    check(
        set(cards) == {str(p["section_tag"]) for p in panels.values()}
        and len(cards) == 3000,
        "Section tag mismatch",
    )
    verified = {}
    for study, core in [(fit, True), (web, False)]:
        check(
            study["material"] == "PlasticDamageConcretePlaneStress",
            "Unexpected wall material",
        )
        seen = set()
        for r in study["runs"]:
            if r.get("mode", "compression") != "compression":
                continue
            target = r["target_mpa"], r["target_strain"]
            key = (*target, r["axis"], r["steps_to_target"])
            args = r["args"] if core else web["args"]
            check(
                key not in seen
                and len(args) == 8
                and all(math.isfinite(v) for v in args)
                and abs(r["peak_mpa"] / target[0] - 1) < 1e-5
                and abs(r["peak_strain"] / target[1] - 1) < 0.001
                and abs(r["initial_E_kPa"] / args[0] - 1) < 1e-6
                and 0 < r["terminal_strength_ratio"] < 1,
                "Peak or modulus mismatch",
            )
            seen.add(key)
            if core:
                check(
                    verified.setdefault(target, args) == args,
                    "Card changed between tests",
                )
        expected = (
            groups
            if core
            else {(web["source_web_mpa"]["fpcc"], web["source_web_mpa"]["epcc"])}
        )
        expected = {(abs(f), abs(e)) for f, e in expected}
        steps = (2000, 4000) if core else (500, 1000, 2000, 4000)
        check(
            seen == {(*k, a, n) for k in expected for a in "XY" for n in steps},
            "Incomplete X or Y compression grid",
        )
    for p in panels.values():
        key = p["confined_peak_mpa"], p["confined_peak_strain"]
        check(
            cards[str(p["section_tag"])] == verified[key],
            "Fitted parameters differ from test",
        )


def verify_cuts(path, files):
    """Resolution and repeat checks on the two-storey XY and two single-storey YX cuts."""

    def load(name):
        src = path / "Cuts" / (name + ".json")
        q = read(src)
        check(
            q["variant"] == "both"
            and not q["rejected"]
            and q["materials"]
            == {k: files[k] for k in ("Calibrated.json", "WebFit.json")},
            "Material sensitivity case changed",
        )
        files["Cuts/" + src.name] = sha(src)
        data = src.with_suffix(".csv")
        files["Cuts/" + data.name] = sha(data)
        with data.open() as f:
            rows = list(csv.DictReader(f))
        check(len(rows) == q["steps"], "Cut history length")
        if "files" in q:
            check(
                files["Cuts/" + data.name] == q["files"][data.name],
                "XY history changed",
            )
        else:
            check(
                all(
                    max(abs(float(r[k])) for r in rows) == v
                    for k, v in q["peak_abs"].items()
                )
                and abs(float(rows[-1]["t_s"]) - q["accepted_s"]) < 1e-9,
                "YX history changed",
            )
        return q

    xy = [load("both_XY_" + code) for code in ("1_1", "1_2", "2_1")]
    check(
        all(
            q["changed"] == 81
            and abs(q["accepted"] - 2.8015625) < 1e-8
            and q["peak"]["max_free_kN"] < 1e-6
            for q in xy
        ),
        "XY local equilibrium",
    )
    check(
        xy[0]["files"]["both_XY_1_1.csv"] == xy[1]["files"]["both_XY_1_2.csv"],
        "XY repeat mismatch",
    )
    changes = [
        abs(xy[-1]["peak"][k] / xy[0]["peak"][k] - 1)
        for k in ("wall16_y_kN", "wall557_y_kN", "edge_strain")
    ]
    for level in (16, 18):
        a, b = (load(f"both_YX_E{level}_{dt}ms") for dt in (10, 5))
        check(
            all(
                len(q["changes"]) == 41
                and abs(q["accepted_s"] - 2.74) < 1e-8
                and q["peak_abs"]["free_force_kN"] < 1e-4
                for q in (a, b)
            ),
            "YX local equilibrium",
        )
        changes.extend(
            abs(b["peak_abs"][k] / a["peak_abs"][k] - 1)
            for k in ("base_X_kN", "base_Y_kN", "base_Z_kN")
        )
    check(max(changes) < 0.01, "Local step sensitivity exceeds 1 percent")
    return changes


def basis(study):
    path = study / "Load_Path/Law"
    files = {
        f: sha(path / f)
        for f in (
            "Calibrated.json",
            "Trial.json",
            "Calibrated_Curves.csv",
            "WebFit.json",
            "Web.json",
            "Curves.csv",
        )
    }
    fit, web = read(path / "Calibrated.json"), read(path / "WebFit.json")
    native = study / "XY_02/Confined_Wall_Panels.json"
    check(
        sha(native)
        == fit["assignments_sha256"]
        == web["cases"]["common_sha256"][native.name]
        == sha(study / "Load_Path/SharedPair/XY" / native.name)
        and fit["trial_sha256"] == files["Trial.json"]
        and fit["curves_sha256"] == files["Calibrated_Curves.csv"]
        and read(path / "Trial.json")["curves_sha256"] == files["Curves.csv"],
        "Unmatched concrete tests",
    )
    check_peaks(fit, web, read(native)["panel_assignments"])
    changes = verify_cuts(path, files)
    return dict(
        inputs=files,
        assignments=sha(native),
        model=web["cases"]["common_sha256"][
            "model/OpenSees_Complete_Model_Data_V118.json"
        ],
        version=fit["version"],
        max_cut_step_change=max(changes),
        scope="Research sensitivity. All wall concrete matrices use separate monotonic compression fits. Cyclic equivalence and engineering acceptance unverified.",
    )


def stage(study):
    from m6_joint_checks import verify_revision

    m = basis(study)
    parent = study / "Load_Path"
    old = parent / "SharedPair"
    verify_revision(old / "Modal_96/Demand.json", m["model"])
    dest = parent / "PeakPair"
    dest.mkdir(exist_ok=False)
    for n in ("Modal_96", "Sizing"):
        copytree(old / n, dest / n)
    for n in ("Maxwell_Check.json", "Pair.json", "build_m6.mjs", "report_m6.py"):
        copy2(old / n, dest / n)
    copy2(old / "Pair.json", dest / "Queued.json")
    verify_revision(dest / "Modal_96/Demand.json", m["model"])
    (dest / "Wall_Fit.json").write_text(json.dumps(m, indent=2, allow_nan=False))
    print("Diagnostic inputs bound", m["max_cut_step_change"])


if __name__ == "__main__":
    import sys

    stage(Path(sys.argv[1]).resolve())
