"""Isolated P28 linear queue shared by Tk and both Studio adapters.
[REF docs/validation/P28_LINEAR.md]
"""

import argparse
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from components.nbc105.p28_linear import NAMES, STATES, TRIALS, require, schedule
from components.nbc105.r90_beam_review import plan
from components.ui import r90_plated_ifc


def queue(root):
    """Reuse the same independent combination and standalone command builders. [REF docs/validation/P28_LINEAR.md]"""
    for name in NAMES:
        schedule(root, name)
    batch, jobs = plan(root)
    require(jobs[-1][0] == "Member-review", "unexpected source workflow")
    for label, args in jobs[:-1]:
        yield batch, label, args
    for name in ("M1", "M6"):
        for trial in TRIALS:
            for state in STATES:
                yield (
                    batch,
                    f"{name}-{trial}-{state}",
                    [
                        "-m",
                        "components.nbc105.p28_interaction",
                        str(root),
                        str(batch / "interaction"),
                        trial,
                        name,
                        state,
                    ],
                )


def execute(root, stop=None):
    """Run the linear study into a new batch folder. [REF docs/validation/P28_LINEAR.md]"""
    from components.model.linear_domain import verified_script
    from components.nbc105 import p28_recorders, p28_review
    from components.ui.opensees_studio_case import load_case
    from components.validation.report_folder import TOGETHER, reports_root

    root = Path(root).resolve()
    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_THREADING_LAYER="SEQUENTIAL",
        PYTHONUTF8="1",
    )

    def run(label, args):
        if stop and stop.exists():
            raise RuntimeError("Stopped between jobs. Earlier results retained.")
        print(label, flush=True)
        subprocess.run(
            [sys.executable, "-X", "utf8", "-u", *args],
            env=env,
            check=True,
            stdin=subprocess.DEVNULL,
        )

    cases = [load_case(root / n) for n in NAMES]
    require(all(r90_plated_ifc._matches(c) for c in cases), "P28 study required")
    if not all(verified_script(c) for c in cases):
        run(
            "Generate paired scripts",
            ["-m", "components.model.linear_domain", str(root), "--scripts"],
        )
    if not all(r90_plated_ifc.page(c) for c in cases):
        r90_plated_ifc.generate(root)
    jobs = list(queue(root))
    batch = jobs[0][0]
    print(batch, flush=True)

    # Serial per layout. Compress only after that layout's three solvers exit.
    def solve(group):
        for _, label, args in group:
            run(label, args)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(solve, [jobs[k : k + 4] for k in range(0, 28, 4)] + [jobs[28:]]))
    for trial in ("P28", *TRIALS):
        for n in NAMES if trial == "P28" else ("M1", "M6"):
            run(
                "Review " + trial + " " + n,
                ["-m", "components.nbc105.p28_linear", str(batch), n, "--trial", trial],
            )
    for n in NAMES:
        run(
            "Static capture " + n,
            ["-m", "components.nbc105.p28_recorders", str(batch), "--layout", n],
        )
    p28_recorders.audit(batch)
    output = reports_root(root / "M0") / TOGETHER / ("P28_linear_" + batch.name)
    from components.nbc105 import p28_connectors
    from components.ui import p28_anchorage

    p28_anchorage.build(root, output / "Anchorage")
    p28_connectors.build(root, output / "Connectors")
    from components.shared.disk_space import compress

    report = p28_review.build(batch, output)
    compress(batch)
    compress(output)
    print(report, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--stop", type=Path)
    execute(**vars(p.parse_args()))
