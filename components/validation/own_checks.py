"""Checks a user can run alone: saved-run status, wall material, solver, braces, code table and the test suite.

[REF docs/source/components/validation/own_checks.py.md]

Each check is an ordinary command with its own log. The programs give the same numbers whoever starts them.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys
import time

from components.inputs.output_contract import atomic_json

ROOT = Path(__file__).resolve().parents[2]
FOLDER = Path("09_SOFTWARE_DIAGNOSTICS") / "My_Checks"
TANGENT = "docs/validation/20261223_WALL_TANGENT/"
CHECKS = dict(
    RUN_HEALTH="Where does every saved NLTHA run stand?",
    CODE_TABLE="NBC 105 result check of the saved results",
    RAYLEIGH="Rayleigh period: floor weights, forces and displacements (NBC 105 §5.1.1)",
    CRACK_FRICTION="Wall material: does shear jump when a crack opens?",
    WALL_STIFFNESS="Wall element: does its stiffness match its force?",
    WALL_SOLVER="Wall panels: which solver order finishes the load cycles?",
    BRACES="Steel brace: stiffness, yield and buckling",
    TEST_SUITE="All software tests (several minutes)")
NEEDS_EXPORT = ("RUN_HEALTH", "CODE_TABLE", "RAYLEIGH")
QUICK = tuple(key for key in CHECKS if key != "TEST_SUITE")
TEST_PARTS, MAX_PARALLEL = 8, 8


def commands(key, exports, out):
    """The command lines of one check. The test suite is split into parts. [REF docs/source/components/validation/own_checks.py.md]"""
    py, exports = [sys.executable, "-u"], [str(Path(e).resolve()) for e in exports]
    pytest = [*py, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=short"]
    if key == "TEST_SUITE":
        files = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").glob("test_*.py"))
        return [[*pytest, *files[i::TEST_PARTS]] for i in range(TEST_PARTS)]
    return [{"RUN_HEALTH": [*py, "-m", "components.nonlinear_time_history.run_health", *exports, "--out", str(out / "Run_Health.csv")],
             "CODE_TABLE": [*py, "-m", "components.nbc105.case_check", *exports],
             "RAYLEIGH": [*py, "-m", "components.nbc105.rayleigh_check", *exports],
             "CRACK_FRICTION": [*py, "-m", "components.validation.crack_friction_check", "--out", str(out / "Crack_Friction")],
             "WALL_STIFFNESS": [*py, TANGENT + "tangent_check.py"],
             "WALL_SOLVER": [*py, TANGENT + "compare_solvers.py", str(out / "Wall_Solver.csv")],
             "BRACES": [*pytest, "tests/test_buckling_braces.py"]}[key]]


def result_line(key, texts):
    """Short result taken from the output of a check. [REF docs/source/components/validation/own_checks.py.md]"""
    lines = [line.strip() for text in texts for line in text.splitlines() if line.strip()]
    if key in ("TEST_SUITE", "BRACES"):
        failed = [line.split(" - ")[0].removeprefix("FAILED ") for line in lines if line.startswith(("FAILED ", "ERROR "))]
        totals = {}
        for line in lines:
            if " in " in line and any(word in line for word in (" passed", " failed", " error")):
                for part in line.strip("= ").split(" in ")[0].split(", "):
                    number, _, word = part.partition(" ")
                    if number.isdigit():
                        totals[word] = totals.get(word, 0) + int(number)
        return ", ".join(f"{n} {word}" for word, n in totals.items()) + (": " + "; ".join(failed) if failed else "")
    if key == "WALL_STIFFNESS":
        kept = [line.rsplit(" ", 1)[1] for line in lines if line.startswith("Error kept")]
        return "Error left after each Newton iteration: " + ", ".join(f"{100 * float(v):.0f}%" for v in kept)
    if key == "WALL_SOLVER":
        return "; ".join(line for line in lines if line.endswith("of 9"))
    if key == "CODE_TABLE":
        lines = [line.removeprefix("[RESULT] ") for line in lines if line.startswith("[RESULT] ")]
        totals = [line.split(": ", 1)[1] for line in lines if line.startswith("NBC 105 check: ")]
        return " | ".join(totals) + "".join(f"\n{line}" for line in dict.fromkeys(line for line in lines if line.startswith("FAIL ")))
    if key == "RAYLEIGH":
        return "\n".join(line.removeprefix("[RESULT] ") for line in lines if line.startswith(("[RESULT] ", "FAILED ")))
    marked = [line.split("] ", 1)[1] for line in lines if line.startswith("[RESULT] ")]
    return marked[-1] if marked else (lines[-1] if lines else "")


def run(exports, keys, *, out=None, tell=print):
    """Run the chosen checks one after another and return (folder, rows).

    [REF docs/source/components/validation/own_checks.py.md]
    """
    unknown = [key for key in keys if key not in CHECKS]
    if unknown or not keys:
        raise ValueError(f"Choose from {', '.join(CHECKS)}. Unknown: {unknown}")
    if not exports and set(NEEDS_EXPORT) & set(keys):
        raise ValueError("The run status, the NBC 105 result check and the Rayleigh check need an export folder.")
    out = Path(out) if out else (Path(exports[0]) if exports else Path.cwd()) / FOLDER / datetime.now().strftime("%Y%m%d_%H%M%S")
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    env = {**os.environ, "MKL_THREADING_LAYER": "SEQUENTIAL", "OMP_NUM_THREADS": "1", "PYTHONUTF8": "1",
           "PYTHONPATH": str(ROOT)}
    rows = [dict(check=CHECKS[key], key=key, status="WAITING", seconds="", result="", log="") for key in CHECKS if key in keys]

    def save():
        atomic_json(out / "Status.json", dict(rows=rows, updated=time.time(), pid=os.getpid()))
        with (out / "Summary.csv").open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    save()
    for row in rows:
        begun = time.time()
        row.update(status="RUNNING", log=f"{row['key']}.log")
        save()
        waiting, active, codes, logs = list(enumerate(commands(row["key"], exports, out))), [], [], []
        limit = min(MAX_PARALLEL, max(1, (os.cpu_count() or 2) // 2))
        while waiting or active:
            while waiting and len(active) < limit:
                i, command = waiting.pop(0)
                logs.append(out / f"{row['key']}_{i}.part")
                stream = logs[-1].open("wb")
                active.append((subprocess.Popen(command, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)), stream))
            for item in [a for a in active if a[0].poll() is not None]:
                item[1].close()
                codes.append(item[0].returncode)
                active.remove(item)
            time.sleep(0.1)
        texts = [p.read_text(encoding="utf-8", errors="replace") for p in logs]
        (out / row["log"]).write_text("\n".join(texts), encoding="utf-8")
        for part in logs:
            part.unlink()
        row.update(status="FAILED" if any(codes) else "DONE", seconds=round(time.time() - begun, 1),
                   result=result_line(row["key"], texts))
        save()
        tell(f"{row['status']:<7}{row['seconds']:>7} s  {row['check']}\n        " + row["result"].replace("\n", "\n        "))
    return out, rows


def main(argv=None):
    """Command line entry. [REF docs/source/components/validation/own_checks.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("exports", type=Path, nargs="*", help="Saved model folders, for example M0 M1")
    parser.add_argument("--checks", nargs="+", choices=tuple(CHECKS), default=list(QUICK))
    parser.add_argument("--out", type=Path, help="New folder for the results; default inside the first export")
    args = parser.parse_args(argv)
    keys = args.checks if args.exports else [k for k in args.checks if k not in NEEDS_EXPORT]
    try:
        out, rows = run(args.exports, keys, out=args.out, tell=lambda text: print(text, flush=True))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print("[SAVED]", out)
    return int(any(row["status"] == "FAILED" for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
