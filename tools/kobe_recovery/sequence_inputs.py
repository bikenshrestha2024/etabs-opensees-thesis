"""Verified Soil C pair inventory for bounded diagnostics. [REF sequence_inputs.py.md]"""

import argparse
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from components.nonlinear_time_history.soil_c_nltha_suite import EXPLICIT_REVIEW
from tools.kobe_recovery import suite_inputs as source

DEFAULT_ROOT = Path(__file__).resolve().parents[2] / "Input_Records_V141"


@dataclass(frozen=True)
class _Component:
    filename: str
    sha256: str
    dt_s: float
    acceleration_g: tuple[float, ...] = field(repr=False)


@dataclass(frozen=True)
class Case:
    """Applied-axis samples in g. Both original tails are retained."""

    event: str
    orientation: str
    dt_s: float
    x_filename: str
    y_filename: str
    x_sha256: str
    y_sha256: str
    x_g: tuple[float, ...] = field(repr=False)
    y_g: tuple[float, ...] = field(repr=False)

    @property
    def samples_xy(self):
        return len(self.x_g), len(self.y_g)

    @property
    def steps(self):
        """Common source intervals available to a prefix diagnostic."""
        return min(self.samples_xy) - 1

    @property
    def duration_s(self):
        return self.steps * self.dt_s

    @property
    def review_required(self):
        return EXPLICIT_REVIEW.get(self.event)

    def metadata(self):
        """Summarize the two immutable inputs without exporting accelerations."""
        return {
            "event": self.event,
            "orientation": self.orientation,
            "units": "g",
            "dt_s": self.dt_s,
            "source_filenames_xy": (self.x_filename, self.y_filename),
            "sha256_xy": (self.x_sha256, self.y_sha256),
            "samples_xy": self.samples_xy,
            "ends_xy_s": tuple((n - 1) * self.dt_s for n in self.samples_xy),
            "common_steps": self.steps,
            "common_end_s": self.duration_s,
            "review_required": self.review_required,
            "qualification": "DIAGNOSTIC_INPUT_ONLY",
        }


def _component(root, row, nested):
    event, c = row["event"], row["component"]
    path = (
        root
        / source.CHECKOUT_EVENT_FOLDERS[event]
        / source.CHECKOUT_COMPONENT_FILENAMES[c]
        if nested
        else root / row["source_filename"]
    )
    if path.resolve(strict=True) != path:
        raise ValueError(f"Redirected source for {event} {c}")
    data, values = source.read_checked_matched(path, row)
    if data["status"] != "SOURCE_REGISTER_MATCH" or not math.isclose(
        data["end_time_s"], (len(values) - 1) * data["dt_s"], rel_tol=0, abs_tol=1e-8
    ):
        raise ValueError(
            f"Invalid source clock or register mismatch for {event} {c}: {data['errors']}"
        )
    return _Component(
        row["source_filename"], data["sha256"], data["dt_s"], tuple(values)
    )


def load_cases(matched_root: str | Path = DEFAULT_ROOT) -> tuple[Case, ...]:
    """Check all 16 matched files before returning any case. No solver or SI conversion."""
    root = Path(matched_root).expanduser().resolve(strict=True)
    rows = source.register_rows()
    nested = any(
        (root / name).exists() for name in source.CHECKOUT_EVENT_FOLDERS.values()
    )
    if nested and any((root / r["source_filename"]).exists() for r in rows.values()):
        raise ValueError("Use one registered layout per source directory")
    cases = []
    for event in source.EVENTS:
        a, b = (_component(root, rows[event, c], nested) for c in "AB")
        if a.dt_s != b.dt_s or len(b.acceleration_g) - len(a.acceleration_g) != int(
            event == "Loma Prieta"
        ):
            raise ValueError(f"Unexpected pair clock for {event}")
        for axis, x, y in (("XY", a, b), ("YX", b, a)):
            cases.append(
                Case(
                    event,
                    axis,
                    x.dt_s,
                    x.filename,
                    y.filename,
                    x.sha256,
                    y.sha256,
                    x.acceleration_g,
                    y.acceleration_g,
                )
            )
    return tuple(cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=DEFAULT_ROOT)
    print(
        json.dumps(
            [m.metadata() for m in load_cases(parser.parse_args().root)],
            indent=2,
            allow_nan=False,
        )
    )
