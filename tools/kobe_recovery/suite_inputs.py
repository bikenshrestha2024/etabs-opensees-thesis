"""Read registered Soil C pairs on their native clocks. No solver or resampling.

[REF docs/programs/35_SOIL_C_PRIMARY_NLTHA_RUNBOOK.md]
[REF docs/ground_motions/seismomatch_20261104/matched_component_register.csv]
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from components.nonlinear_time_history.soil_c_nltha_suite import (
    EVENT_ORDER,
    UNIT_FACTOR_M_S2,
    register_rows,
)
from tools.verify_matched_waveforms import (
    CHECKOUT_COMPONENT_FILENAMES,
    CHECKOUT_EVENT_FOLDERS,
    read_checked_matched,
)

EVENTS = EVENT_ORDER


@dataclass(frozen=True)
class Motion:
    """Coordinates refer to the applied axes. Source hashes cover original file bytes."""

    event: str
    orientation: str
    dt_s: float
    x_sha256: str
    y_sha256: str
    end_times_s: tuple[float, float]
    x_m_s2: tuple[float, ...] = field(repr=False)
    y_m_s2: tuple[float, ...] = field(repr=False)

    @property
    def duration_s(self) -> float:
        """Last time covered by both records. Both source tails remain intact."""
        return min(self.end_times_s)


def _read_component(root, nested, row):
    event, c = row["event"], row["component"]
    path = (
        root / CHECKOUT_EVENT_FOLDERS[event] / CHECKOUT_COMPONENT_FILENAMES[c]
        if nested
        else root / row["source_filename"]
    )
    if path.resolve(strict=True) != path:
        raise ValueError(f"{event} {c} source resolves outside its registered location")
    check, values = read_checked_matched(path, row)
    if check["status"] != "SOURCE_REGISTER_MATCH":
        raise ValueError(f"{event} {c} failed source verification {check['errors']}")
    dt, end = check["dt_s"], check["end_time_s"]
    if not math.isclose((len(values) - 1) * dt, end, rel_tol=0, abs_tol=1e-8):
        raise ValueError(f"{event} {c} sample count disagrees with the source clock")
    # Registered Acc(g) to SI once, with no additional spectral factor.
    return check, tuple(value * UNIT_FACTOR_M_S2 for value in values)


def _pairs(matched_root, events):
    root = Path(matched_root).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(root)
    rows = register_rows()
    nested = any((root / CHECKOUT_EVENT_FOLDERS[e]).exists() for e in events)
    if nested and any(
        (root / rows[e, c]["source_filename"]).exists() for e in events for c in "AB"
    ):
        raise ValueError("Use one registered layout per source directory")
    result = {}
    for event in events:
        a, b = (_read_component(root, nested, rows[event, c]) for c in "AB")
        if a[0]["dt_s"] != b[0]["dt_s"]:
            raise ValueError(f"{event} A/B source time steps differ")
        # Loma Prieta B has one extra recorded sample. Preserve it even after swapping.
        if len(b[1]) - len(a[1]) != int(event == "Loma Prieta"):
            raise ValueError(f"{event} unexpected A/B sample count difference")
        for orientation, (x, ax), (y, ay) in (("XY", a, b), ("YX", b, a)):
            result[event, orientation] = Motion(
                event,
                orientation,
                x["dt_s"],
                x["sha256"],
                y["sha256"],
                (x["end_time_s"], y["end_time_s"]),
                ax,
                ay,
            )
    return result


def load_suite(matched_root: str | Path) -> dict[tuple[str, str], Motion]:
    """Verify all 16 files once, then return the eight XY and eight YX inputs."""
    return _pairs(matched_root, EVENTS)


def load_pair(matched_root: str | Path, event: str, orientation: str) -> Motion:
    """Verify just the two files of one named event."""
    if event not in EVENTS or orientation not in ("XY", "YX"):
        raise ValueError("Expected a registered Soil C event and XY or YX")
    return _pairs(matched_root, (event,))[event, orientation]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matched_root", type=Path)
    args = parser.parse_args()
    suite = load_suite(args.matched_root)
    print(
        json.dumps(
            [
                {
                    "event": m.event,
                    "orientation": m.orientation,
                    "dt_s": m.dt_s,
                    "samples_xy": [len(m.x_m_s2), len(m.y_m_s2)],
                    "end_times_s": m.end_times_s,
                    "common_end_s": m.duration_s,
                    "x_sha256": m.x_sha256,
                    "y_sha256": m.y_sha256,
                    "input_units": "g",
                    "output_units": "m/s2",
                    "factor": UNIT_FACTOR_M_S2,
                }
                for m in suite.values()
            ],
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
