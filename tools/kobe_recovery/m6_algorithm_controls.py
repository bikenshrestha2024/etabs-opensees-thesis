"""Compare algorithms on the same problematic cut before attempting building changes."""

import sys, os, csv, json, time, math
from pathlib import Path
from types import SimpleNamespace
from hashlib import sha256


class Strategy:
    def __init__(self, api, name, flag="-initialThenCurrent"):
        if name not in {
            "baseline",
            "search",
            "krylov",
            "bisection",
            "initial_current",
            "fallback",
        }:
            raise ValueError("Unknown algorithm")
        self.api = api
        self.name = name
        self.flag = flag
        self.calls = []
        self.current = None

    def __getattr__(self, name):
        return getattr(self.api, name)

    def algorithm(self, method):
        self.current = method
        if self.name == "initial_current" or method == "NewtonInitialThenCurrent":
            self.current = "NewtonInitialThenCurrent"
            return self.api.algorithm("Newton", self.flag)
        if method == "Newton":
            if self.name == "krylov":
                self.current = "KrylovNewton"
            elif self.name == "search":
                self.current = "NewtonLineSearch"
            elif self.name == "bisection":
                self.current = "NewtonLineSearch"
        if self.name == "bisection" and self.current == "NewtonLineSearch":
            return self.api.algorithm(
                self.current, "-type", "Bisection", "-maxIter", 20
            )
        return self.api.algorithm(self.current)

    def analyze(self, n, *args):
        start = self.api.getTime()
        code = self.api.analyze(n, *args)
        if args:
            self.calls.append(
                (start - 1, args[0], self.current, code, self.api.testIter())
            )
        return code


def trial(h, pier, dyn, study, level, side, node, component, end, split, name):
    key = f"{node}_{name}_{split}_{round(end * 1e7)}"
    folder = study / "Load_Path/Algorithms"
    folder.mkdir(exist_ok=True)
    report = folder / (key + ".json")
    if report.exists() or report.with_suffix(".csv").exists():
        raise FileExistsError(report)
    data = dyn.inputs(h, pier, study, "YX", level, side, end, committed=True)
    if node not in data.xyz or node in data.top or node in data.base:
        raise ValueError("Unexpected cut")
    if __package__:
        from .m6_newton_probe import verify_newton
    else:
        from m6_newton_probe import verify_newton
    flag = (
        verify_newton(h.ops)["flag"]
        if name in {"initial_current", "fallback"}
        else None
    )
    api = Strategy(h.ops, name, flag)
    env = SimpleNamespace(**vars(h))
    env.ops = api
    tic = time.perf_counter()
    try:
        rows, failed = dyn.replay(
            env,
            pier,
            data,
            None,
            True,
            node,
            split=split,
            component=component,
            fallback=name == "fallback",
        )
    finally:
        api.wipe()
    elapsed = time.perf_counter() - tic
    if not all(math.isfinite(v) for row in rows for v in row):
        raise ValueError("Nonfinite cut response")
    if (
        not rows
        or len(api.calls) != len(rows) + len(failed)
        or sum(c[3] != 0 for c in api.calls) != len(failed)
    ):
        raise ValueError("Incomplete history")
    path = report.with_suffix(".csv")
    with path.open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "time_s",
                "dt_s",
                "imposed_error",
                "iterations",
                "rhs",
                "free_kN",
                "free_kNm",
                "watch_kN",
                "watch_m",
                "base_X_kN",
                "base_Y_kN",
                "base_Z_kN",
            ]
        )
        w.writerows(rows)
    result = dict(
        name=name,
        node=node,
        verified_flag=flag,
        dof=component + 1,
        storey=level,
        end=end,
        split=split,
        model=data.model,
        motion=data.input_sha256,
        accepted=rows[-1][0],
        retries=len(failed),
        first_rejection=failed[0][0] if failed else None,
        elapsed=elapsed,
        attempts=len(api.calls),
        iterations=sum(c[4] for c in api.calls),
        peaks=[max((r[j] for r in rows), key=abs) for j in range(5, 12)],
        csv_sha256=sha256(path.read_bytes()).hexdigest(),
        calls=api.calls,
    )
    with report.open("x") as f:
        json.dump(result, f, allow_nan=False)
    print(
        key,
        round(rows[-1][0], 6),
        len(failed),
        round(elapsed, 1),
        result["peaks"][:3],
        flush=True,
    )


if __name__ == "__main__":
    for key in ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[key] = "1"
    import psutil

    proc = psutil.Process()
    proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    proc.cpu_affinity([proc.cpu_affinity()[-1]])
    sys.path.insert(0, str(Path.cwd()))
    import edge_history as h

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import m6_pier as pier
    import m6_pier_dynamic as dyn

    import argparse

    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--initial", action="store_true")
    group.add_argument("--fallback", action="store_true")
    opt = cli.parse_args()
    study = Path.cwd() / "M6_Edge_Kobe"
    for args in [
        (15, True, 19579, 0, 2.90),
        (5, False, 12567, 0, 2.935),
        (2, "centre", 19355, 1, 2.935),
        (7, False, 12511, 0, 2.935),
    ]:
        for split in (1, 2):
            for name in (
                ("initial_current",)
                if opt.initial
                else ("fallback",)
                if opt.fallback
                else ("krylov", "search", "bisection")
                if args[2] == 19579
                else ("baseline", "krylov")
            ):
                if (
                    psutil.virtual_memory().available < 2**31
                    or proc.memory_info().peak_wset > 2**30
                ):
                    raise RuntimeError("Memory limit")
                trial(h, pier, dyn, study, *args, split, name)
