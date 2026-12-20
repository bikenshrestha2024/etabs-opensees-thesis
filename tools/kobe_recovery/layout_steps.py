"""Bounded local step prediction for the native paired layout workers.

[REF layout_steps.py.md] The global force/path controller remains in the pinned runtime.
"""

import csv
import math

from .m6_fitted_kobe import DISP, DT, DUAL, RHS, DualTest
from .m6_substep_plan import advance

EPS = 1e-9
CAP = 12
DEPTH = 7


class History:
    """Offer up to two 5+5 ms intervals after two consecutive failed coarse steps."""

    def __init__(self):
        self.previous = False
        self.remaining = 0
        self.prior_halves = set()
        self.quarters = set()

    def levels(self):
        if not self.remaining and not self.quarters:
            return ()
        return tuple(
            level
            for half in (0, 1)
            for level in ((2, 2) if half in self.quarters else (1,))
        )

    def update(self, rejected, count, failed_halves=()):
        # Anticipate a 5 ms cut only at a repeatedly failed position.
        current = set(failed_halves) - self.quarters
        prior_split = bool(self.quarters)
        self.quarters = current & self.prior_halves
        self.prior_halves = current
        if self.remaining:
            self.remaining -= 1
            self.previous = False
        elif prior_split:
            self.previous = False
        elif rejected and count >= 2:
            if self.previous:
                self.remaining = 2
                self.previous = False
            else:
                self.previous = True
        else:
            self.previous = False


class TrialTest(DualTest):
    """Supplement raw testIter on rejection with the final stored dual-test pair."""

    def __init__(self, ops, attempts, rejections):
        super().__init__(ops, attempts, RHS)
        self.failed_halves = set()
        self.rejections = rejections
        self.extra = csv.writer(rejections)
        self.extra.writerow(
            [
                "from_s",
                "dt_s",
                "method",
                "test",
                "code",
                "raw_test_iter",
                "stored_index_1based",
                "correction_norm",
                "mixed_rhs_norm",
            ]
        )

    def analyze(self, count, dt):
        start = self.ops.getTime()
        limit, method = self.limit, self.method
        rc = super().analyze(count, dt)
        if rc:
            if abs(dt - DT / 2) < EPS:
                self.failed_halves.add(round(start * 200) % 2)
            n = self.ops.testIter()
            values = self.ops.testNorm()
            measured = ("", "", "")
            if rc == -3 and n == limit + 1 and len(values) == 2 * limit:
                pair = values[limit - 1], values[-1]
                if all(math.isfinite(v) and v >= 0 for v in pair) and (
                    pair[0] > DISP or pair[1] > RHS
                ):
                    measured = (limit, *pair)
            self.extra.writerow([start, dt, method, DUAL, rc, n, *measured])
            self.rejections.flush()
        return rc


class Controller:
    def __init__(self, h, attempts, plan, tags, rejections, *, force_halves=False):
        self.force_halves = force_halves
        self.h = h
        self.tags = frozenset(tags)
        self.dual = TrialTest(h.ops, attempts, rejections)
        self.history = History()
        self.step = 0
        self.stream = plan
        self.log = csv.writer(plan)
        self.log.writerow(
            [
                "from_s",
                "target_s",
                "planned_halves",
                "accepted",
                "rejected",
                "planned_depths",
            ]
        )

    def __call__(self, ops, dt, **kwargs):
        state = kwargs["diagnostics"]
        start = float(ops.getTime())
        if not (
            ops is self.h.ops
            and abs(dt - DT) < EPS
            and abs(start - self.step / 100) < EPS
            and self.step < 4094
            and kwargs.get("depth", 0) == 0
            and state["recovery_strategy"] == "LINE_SEARCH_ON_SUBDIVISION"
            and state.get("convergence_test", "NormDispIncr") == "NormDispIncr"
            and state.get("final_relaxed_tolerance") is None
            and state.get("newmark_reference_dt_s") is None
            and state["maxwell_rollback_tags"] == self.tags
            and callable(kwargs.get("on_accept"))
            and callable(kwargs.get("on_reject"))
        ):
            raise ValueError("Changed solver, clock, rollback or tolerance policy")
        state.update(
            convergence_tolerance=DISP,
            convergence_max_iterations=CAP,
            primary_algorithm="ModifiedNewton",
        )
        kwargs["max_depth"] = DEPTH
        prior = state.get("failed_attempts", 0)
        self.dual.failed_halves.clear()
        levels = self.history.levels() or ((1, 1) if self.force_halves else ())
        if levels:
            count = advance(self.h.shared_advance, self.dual, dt, kwargs, levels)
        else:
            count = self.h.shared_advance(self.dual, dt, **kwargs)
        rejected = state.get("failed_attempts", 0) - prior
        end = (self.step + 1) / 100
        if not (
            count >= max(1, len(levels))
            and rejected >= 0
            and abs(ops.getTime() - end) < EPS
        ):
            raise RuntimeError("Missing accepted subdivision or wrong endpoint")
        self.log.writerow(
            [start, end, int(bool(levels)), count, rejected, " ".join(map(str, levels))]
        )
        self.stream.flush()
        self.history.update(rejected, count, self.dual.failed_halves)
        self.step += 1
        return count


def replay(file, through):
    """Price only identical accepted grids. Report any dissimilar intervals separately."""
    if not math.isfinite(through) or not 0 <= through <= 40.94:
        raise ValueError("Invalid accepted horizon")
    n = math.floor((through + EPS) / DT)
    policy = History()
    measured = skipped = 0.0
    eligible = hits = unpriced = accepted = failed = 0
    with file.open(encoding="utf8", newline="") as stream:
        attempts = csv.DictReader(line for line in stream if line.endswith("\n"))
        for i in range(n):
            now = i / 100
            end = (i + 1) / 100
            split = policy.levels()
            halves = {}
            rejects = count = 0
            rejected_coarse = 0.0
            while now < end - EPS:
                a = next(attempts, None)
                if not a:
                    raise ValueError("Missing attempted step")
                dt = float(a["dt_s"])
                cost = float(a["solve_s"])
                if not (
                    abs(float(a["from_s"]) - now) < EPS
                    and 0 < dt <= end - now + EPS
                    and math.isfinite(cost)
                    and cost >= 0
                ):
                    raise ValueError("Invalid recorded trial clock or cost")
                measured += cost
                if int(a["result"]):
                    if abs(dt - DT) < EPS:
                        rejected_coarse += cost
                    elif abs(dt - DT / 2) < EPS:
                        index = round(now * 200) % 2
                        halves[index] = halves.get(index, 0.0) + cost
                    rejects += 1
                    continue
                if not (
                    float(a["rhs_limit"]) == RHS
                    and int(a["max_iterations"]) == CAP
                    and 0 < int(a["iterations"]) <= CAP
                    and 0 <= float(a["mixed_rhs_norm"]) <= RHS
                    and 0 <= float(a["correction_norm"]) <= DISP
                ):
                    raise ValueError("Unexpected accepted convergence criteria")
                count += 1
                now += dt
            if split:
                eligible += 1
                if (
                    count >= len(split)
                    and rejected_coarse
                    and policy.quarters.issubset(halves)
                ):
                    hits += 1
                    skipped += rejected_coarse + sum(halves[k] for k in policy.quarters)
                else:
                    unpriced += 1
            accepted += count
            failed += rejects
            policy.update(rejects, count, halves)
    return {
        "through_s": n / 100,
        "accepted": accepted,
        "rejections": failed,
        "observed_native_s": measured,
        "proposed_intervals": eligible,
        "matched_intervals": hits,
        "unpriced_intervals": unpriced,
        "observed_rejected_coarse_s_in_matches": skipped,
    }
