"""Independent fixed-strain check of the wall reassembly incident. [REF wall_point.py.md]"""

import argparse
import csv
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

# Dimensionless strength ratio and floating-point branch cutoff used in the
# pinned implementation. [REF wall_source.py REVISION, FILE lines 176–180, 342]
K = math.sqrt(2) * (1.16 - 1) / (2 * 1.16 - 1)
EPS = 1e-14
LIMIT_KPA = 1e-7
ZERO = (0.0, 0.0, 0.0)
Triple = tuple[float, float, float]


@dataclass(frozen=True)
class State:
    """Committed strains and two damage thresholds in kPa. [REF wall_point.py.md]"""

    strain: Triple
    plastic: Triple
    compression: float
    tension: float


def _triple(values):
    if len(values) != 3 or not all(map(math.isfinite, values)):
        raise ValueError("Expected three finite in-plane components")
    return tuple(values)


def _distance(a, b):
    return max(abs(x - y) for x, y in zip(a, b, strict=True))


def _stress(half, shear, radius, high, low):
    # Map two principal values back to the original coordinate axes.
    mid = (high + low) / 2
    weight = (high - low) / (2 * radius) if radius else 0
    return _triple((mid + weight * half, mid - weight * half, weight * shear))


@dataclass(frozen=True)
class Coupon:
    """Web arguments E, ν, ft, f0, β, Ap, An, Bn (stress in kPa). [REF wall_point.py.md]"""

    modulus: float
    nu: float
    tensile: float
    threshold: float
    beta: float
    ap: float
    an: float
    bn: float

    @property
    def initial(self):
        return State(
            ZERO, ZERO, self.threshold * (math.sqrt(2) - K) / math.sqrt(3), self.tensile
        )

    def advance(self, state, strain, *, restore):
        """Form a single candidate. The caller decides whether to commit this state."""
        strain = _triple(strain)
        a, b, gamma = [e - p for e, p in zip(strain, state.plastic, strict=True)]
        # Invariants of C:(strain - plastic) in engineering-shear coordinates.
        mean = self.modulus * (a + b) / (2 * (1 - self.nu))
        shear_modulus = self.modulus / (2 * (1 + self.nu))
        half, shear = shear_modulus * (a - b), shear_modulus * gamma
        radius = math.hypot(half, shear)
        high, low = mean + radius, mean - radius
        c1, c2 = min(0, high), min(0, low)
        t1, t2 = max(0, high), max(0, low)
        compression = (math.hypot(c1, c2, c1 - c2) + K * (c1 + c2)) / math.sqrt(3)
        tension = math.sqrt(t1 * t1 + t2 * t2 - 2 * self.nu * t1 * t2)
        plastic = state.plastic
        scale = 1.0
        discarded = None
        effective = (mean + half, mean - half, shear)
        work = sum(
            s * (e - old)
            for s, e, old in zip(effective, strain, state.strain, strict=True)
        )
        if compression - state.compression > EPS and work > 0:
            # The return is radial, so C^{-1} applied to the trial stress
            # recovers the current elastic strain without a matrix inverse.
            fraction = self.beta * self.modulus * work / (high**2 + low**2)
            trial = 1 - fraction
            if (
                max(
                    compression * trial - state.compression,
                    tension * trial - state.tension,
                )
                > EPS
            ):
                scale = trial
                plastic = tuple(
                    p + fraction * e
                    for p, e in zip(plastic, (a, b, gamma), strict=True)
                )
            else:
                discarded = {
                    "candidate_scale": trial,
                    "trial_compression_kPa": compression,
                    "scaled_compression_kPa": compression * trial,
                    "prior_compression_kPa": state.compression,
                    "trial_tension_kPa": tension,
                    "scaled_tension_kPa": tension * trial,
                    "prior_tension_kPa": state.tension,
                }
            if discarded is None or not restore:
                compression *= trial
                tension *= trial
        rc = compression if compression - state.compression > EPS else state.compression
        rt = tension if tension - state.tension > EPS else state.tension
        y = math.sqrt(rc / self.initial.compression)
        negative = max(EPS, (1 - self.an) / y + self.an * math.exp(self.bn * (1 - y)))
        positive = max(
            EPS, self.tensile / rt * math.exp(self.ap * (1 - rt / self.tensile))
        )
        stress = _stress(
            half,
            shear,
            radius,
            scale * (c1 * negative + t1 * positive),
            scale * (c2 * negative + t2 * positive),
        )
        return State(strain, plastic, rc, rt), stress, discarded


def _replay(coupon, rows, *, restore):
    state = coupon.initial
    max_error = max_hold = 0.0
    events = []
    for row in rows:
        state, stress, event = coupon.advance(state, row["strain"], restore=restore)
        _, held, _ = coupon.advance(state, state.strain, restore=restore)
        max_error = max(max_error, _distance(stress, _triple(row["stress_kPa"])))
        shift = _distance(stress, held)
        max_hold = max(max_hold, shift)
        if event is not None:
            events.append(
                dict(event, clock=row["clock"], stage=row["stage"], change_kPa=shift)
            )
    return {
        "max_difference_from_recorded_kPa": max_error,
        "max_held_change_kPa": max_hold,
        "last_stress_kPa": stress,
        "last_held_kPa": held,
        "events": events,
    }


def check(root):
    """Compare the private reference point and held-strain observation. [REF wall_point.py.md]"""
    review = root / "Joint_Review"
    archive = review / "MassRecovery"
    raw = (review / "Consistency" / "ReferencePoint" / "Report.json").read_bytes()
    trial = (root / "Fitted_Kobe" / "Cube" / "XY" / "Trial.json").read_bytes()
    source = json.loads((archive / "Report.json").read_bytes())
    history = (archive / "stress2p5.csv").read_bytes()
    report = json.loads(raw)
    setup = json.loads(trial)
    path = report["point_path"]
    point = report["results"][-1]
    first = point["first"]
    if not (
        report["model_sha256"] == source["model_sha256"]
        and report["history_sha256"]
        == source["cases"]["stress2p5"]["sha256"]
        == hashlib.sha256(history).hexdigest()
        and setup["scope"] == "M6"
        and setup["software"] == "3.8.0"
        and setup["wall_concrete"] == source["fitted_web"]
        and setup["coupons"][0]["target_mpa"] == 36
        and setup["coupons"][0]["args_kPa"] == setup["coupons"][1]["args_kPa"]
        and first["layer"] == [106048, 4, 1]
        and first["max_strain_change"] == 0
        and len(path) == 437
        and first["strain"][:3] == path[-1]["strain"]
        and first["before_kPa"][:3] == path[-1]["stress_kPa"]
        and abs(point["t"] - 0.8325) < 1e-10
        and point["t"] == path[-1]["clock"]
    ):
        raise ValueError("Unexpected material, point, history or reassembly event")
    recorded = csv.DictReader(history.decode("utf8").splitlines())
    clock = [
        float(item["t"]) for item in recorded if 0 < float(item["t"]) <= point["t"]
    ]
    for phase, entries, expected in (
        ("gravity", path[:5], [n / 5 for n in range(1, 6)]),
        ("motion", path[5:], clock),
    ):
        for row, t in zip(entries, expected, strict=True):
            if row["stage"] != phase or not abs(row["clock"] - t) < 1e-10:
                raise ValueError("Unexpected point clock")
    card = Coupon(*_arguments(setup["coupons"][0]["args_kPa"]))
    original = _replay(card, path, restore=False)
    restored = _replay(card, path, restore=True)
    held = _triple(first["after_kPa"][:3])
    if not (
        original["max_difference_from_recorded_kPa"] <= LIMIT_KPA
        and abs(original["max_held_change_kPa"] - first["max_stress_change_kPa"])
        <= LIMIT_KPA
        and first["max_stress_change_kPa"] > LIMIT_KPA
        and _distance(original["last_held_kPa"], held) <= LIMIT_KPA
        and _distance(restored["last_stress_kPa"], held) <= LIMIT_KPA
        and restored["max_held_change_kPa"] <= LIMIT_KPA
        and len(original["events"]) == 1
        and original["events"][0]["clock"] == point["t"]
    ):
        raise ValueError(
            "The observed stress history or its mechanism did not reproduce"
        )
    return {
        "rows": len(path),
        "point_sha256": hashlib.sha256(raw).hexdigest(),
        "trial_sha256": hashlib.sha256(trial).hexdigest(),
        "original": original,
        "restored": restored,
    }


def _arguments(args):
    if len(args) != 8 or not all(map(math.isfinite, args)):
        raise ValueError("Incomplete material arguments")
    return args


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("one_metre", type=Path)
    print(json.dumps(check(parser.parse_args().one_metre), indent=2, allow_nan=False))
