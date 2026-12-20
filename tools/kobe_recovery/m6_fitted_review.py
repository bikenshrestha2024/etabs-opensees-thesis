"""Local read-only monitor for fitted M6 trials. [REF m6_fitted_review.py.md]"""

import argparse
import csv
import hashlib
import json
import math
import time
from datetime import datetime
from pathlib import Path

DIR = Path("Fitted_Kobe")
STRESS_PATH = "Joint_Review/Consistency/Review.html"
STRESS_LINK = "../" + STRESS_PATH
HISTORIES = (
    "Ground_Acceleration.csv",
    "Building_History.csv",
    "Storey_Centre_History.csv",
    "Physical_32_Reactions.csv",
    "Native_Device_History.csv",
    "Opening_Shears.csv",
    "Joint_Actions.csv",
    "Member_History.csv",
    "Accepted_Energy.csv",
    "Committed_Iterations.csv",
    "Rejected_Iterations.csv",
    "Failure_Window_405_474.csv",
    "Wall_Scan.csv",
    "Scan_Nodes.csv",
    "Coupling_Scan.csv",
    "Coupling_Events.json",
    "Wall_Scan_Nodes.csv",
    "Trial.json",
    "Stopped.json",
)
COLUMNS = (
    "time_s",
    "roof_X_m",
    "roof_Y_m",
    "base_Fx_kN",
    "base_Fy_kN",
    "max_drift_X",
    "max_drift_Y",
)


def local_report(path):
    """Offer a published report only at its expected, non-redirected location."""
    try:
        if path.is_file() and path.stat().st_size and path.resolve() == path.absolute():
            return path
    except (OSError, RuntimeError):
        return None
    return None


def stress_file(root):
    """Only the registered Fitted_Kobe study may link its sibling stress checks."""
    root = root.absolute()
    if root.name != DIR.name:
        return None
    return local_report(root.parent / STRESS_PATH)


def read(path):
    return json.loads(path.read_bytes())


def stopped(folder):
    """A stop notice belongs only to the frozen worker receipt it identifies."""
    marker = folder / "Stopped.json"
    if not marker.is_file():
        return False
    progress = (folder / "Progress.json").read_bytes()
    notice = read(marker)
    if (
        not isinstance(notice, dict)
        or notice.get("progress_sha256") != hashlib.sha256(progress).hexdigest()
    ):
        raise ValueError("Stop notice differs from worker receipt")
    return True


def rows(path):
    # A writer can be between two CSV cells when we take the snapshot.
    with path.open(encoding="utf8", newline="") as f:
        yield from csv.DictReader(line for line in f if line.endswith("\n"))


def series(path, end):
    points = []
    for r in rows(path):
        t = float(r["time_s"])
        if t > end + 1e-9:
            break
        p = [
            float(r[c]) * scale
            for c, scale in zip(COLUMNS, (1, 1000, 1000, 1, 1, 100, 100), strict=True)
        ]
        if not all(map(math.isfinite, p)) or (points and t <= points[-1][0]):
            raise ValueError("Invalid or duplicate station")
        points.append(p)
    if not points or points[0][0] != 0 or abs(points[-1][0] - end) > 1e-9:
        raise ValueError("Awaiting the complete building history")
    return points


def collect(root, axis, variant="Cube"):
    if axis not in ("XY", "YX") or variant not in (
        "Cube",
        "CubeHalf",
        "Primary",
        "Half",
    ):
        raise ValueError("Unknown fitted case")
    folder = root / variant / axis
    path = folder / "Progress.json"
    info = read(path)
    if info["layout"] != "M6" or info["orientation"] != axis:
        raise ValueError("Wrong layout or orientation")
    end = float(info["accepted_s"])
    item = {
        "axis": axis,
        "status": info["status"],
        "time": end,
        "stamp": path.stat().st_mtime,
        "files": [],
    }
    if info["status"] in ("FAILED", "ASSEMBLY", "GRAVITY", "INTERRUPTED"):
        return item
    if (
        info["status"]
        not in ("DYNAMIC", "FULL SOLVER COMPLETE", "BOUNDED SOLVER COMPLETE")
        or info.get("failure")
        or info["target_s"] != 40.94
        or not 0 < end <= 40.94 + 1e-9
        or (
            info["status"] == "FULL SOLVER COMPLETE"
            and (not info["full_record"] or abs(end - 40.94) > 1e-9)
        )
    ):
        raise ValueError("Invalid clock or state")
    trial = folder / "Trial.json"
    card = read(trial)
    scope = info["scope"]
    if not (
        scope["wall_control"] == card["trial_type"] == "FITTED_WALL_RESEARCH"
        and hashlib.sha256(trial.read_bytes()).hexdigest()
        == scope["fitted_trial_sha256"]
        and scope["layout"] == "M6"
        and scope["orientation"] == axis
        and scope["wall_card_sha256"] == card["assignment"]
        and scope["motion"]["event"] == "Kobe"
        and scope["motion"]["runtime_duration_s"] == 40.94
        and (scope["slab_panels"], scope["wall_panels"], scope["shear_hinges"])
        == (14800, 4250, 100)
        and card["dt_s"] == (0.005 if variant.endswith("Half") else 0.01)
        and card["tolerance"] == 1e-8
        and card["mixed_rhs_limit"] == (0.001 if variant.endswith("Half") else 0.01)
        and card["coupons"][0]["target_mpa"]
        == (36 if variant.startswith("Cube") else 45)
        and card.get("cylinder_factor") == (0.8 if variant.startswith("Cube") else None)
        and len(card["coupons"]) == 16
        and card["test"] == "NormDispAndUnbalance"
        and len(scope["physical_supports"]) == 32
        and len(scope["active_fvd_tags"]) == 40
        and scope["header_attachment"] == "SHARED_NODES"
    ):
        raise ValueError("Changed fitted trial or assembly")
    for c in card["coupons"]:
        if not math.isclose(c["peak_mpa"], c["target_mpa"], rel_tol=1e-5):
            raise ValueError("Changed coupon")
    points = series(folder / "Building_History.csv", end)
    if len(points) != info["accepted_states"]:
        raise ValueError("Unmatched building stations")
    times = [r[0] for r in points[1:]]
    matches = []
    attempts = folder.parent / (axis + "_attempts.csv")
    rejected_s = solves = 0.0
    for a in rows(attempts):
        if len(matches) == len(times):
            break
        secs = float(a["solve_s"])
        if not math.isfinite(secs) or secs < 0:
            raise ValueError("Invalid solver timing")
        solves += secs
        if int(a["result"]) == 0:
            if not (
                math.isclose(
                    float(a["from_s"]), points[len(matches)][0], rel_tol=0, abs_tol=1e-9
                )
                and math.isclose(
                    float(a["from_s"]) + float(a["dt_s"]),
                    times[len(matches)],
                    rel_tol=0,
                    abs_tol=1e-9,
                )
            ):
                raise ValueError("Attempt clock and recorder disagree")
            rhs = float(a["mixed_rhs_norm"])
            correction = float(a["correction_norm"])
            if not (
                0 <= rhs <= card["mixed_rhs_limit"]
                and 0 <= correction <= card["tolerance"]
            ):
                raise ValueError("Accepted test exceeds its limit")
            matches.append(rhs)
        else:
            rejected_s += secs
    if not matches or len(matches) != len(times):
        raise ValueError("Waiting for logged solver steps")
    elapsed = float(info["elapsed_dynamic_s"])
    if not math.isfinite(elapsed) or elapsed <= 0:
        raise ValueError("Invalid elapsed time")
    if not all(
        math.isfinite(float(info["gauge"]["ASSEMBLED_EQUILIBRIUM/0/max_" + x]))
        for x in ("force_kN", "moment_kNm")
    ):
        raise ValueError("Nonfinite residual")
    if info["status"] == "DYNAMIC" and stopped(folder):
        item["status"] = "STOPPED"
    item.update(
        variant=variant,
        points=points,
        retries=info["failed_attempts"],
        seconds=elapsed,
        cost=elapsed * 0.01 / end,
        force=info["gauge"]["ASSEMBLED_EQUILIBRIUM/0/max_force_kN"],
        moment=info["gauge"]["ASSEMBLED_EQUILIBRIUM/0/max_moment_kNm"],
        rhs=max(matches),
        rhsLimit=card["mixed_rhs_limit"],
        solver=card["algorithm"],
        solve_s=solves,
        rejected_s=rejected_s,
        peak=card["coupons"][0]["peak_mpa"],
        files=[name for name in HISTORIES if (folder / name).is_file()],
    )
    return item


def publish(root):
    cases = []
    for axis in ("XY", "YX"):
        try:
            cases.append(collect(root, axis))
        except (
            OSError,
            ValueError,
            IndexError,
            TypeError,
            KeyError,
            ArithmeticError,
            csv.Error,
        ) as err:
            cases.append(
                {"axis": axis, "status": "Check receipts", "reason": type(err).__name__}
            )
    links = [
        path
        for path in (
            "Batch.html",
            "../Joint_Review/ReformForce/Report.json",
            "../Joint_Review/CutRecovery/Report.json",
            "../Layouts_Study/Mesh.html",
            "../Layouts_Study/Comparison.html",
            "../Joint_Review/CutCube/Report.json",
            "../Joint_Review/CutCubeExtended/Report.json",
            "Wall_Basis.xlsx",
            "Wall_Basis.docx",
            "Review.html",
        )
        if (root / path).is_file()
    ]
    if stress_file(root):
        links.insert(0, STRESS_LINK)
    packed = json.dumps(
        {
            "cases": cases,
            "links": links,
            "updated": datetime.now().astimezone().isoformat(timespec="seconds"),
        },
        allow_nan=False,
    )
    template = Path(__file__).with_name("fitted_review.html").read_text(encoding="utf8")
    target = root / "Cube.html"
    temp = target.with_suffix(".tmp")
    temp.write_text(
        template.replace("__RESULTS__", packed.replace("<", "\\u003c")), encoding="utf8"
    )
    temp.replace(target)
    return cases


def watch(root):
    last = time.time()
    while True:
        try:
            items = publish(root)
            if all(
                c["status"] in ("FAILED", "STOPPED", "FULL SOLVER COMPLETE")
                for c in items
            ):
                return
            last = max(last, *(c.get("stamp", 0) for c in items))
        except PermissionError:
            pass
        if time.time() - last > 1800:
            return
        time.sleep(30)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true")
    if parser.parse_args().watch:
        watch(DIR)
    else:
        publish(DIR)
