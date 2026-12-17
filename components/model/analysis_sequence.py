"""Ordered analysis sequence for one converted export: what each stage needs and what is saved.

[REF docs/source/components/model/analysis_sequence.py.md]

The order follows the project run order (00_READ_FIRST_RUN_ORDER.md and
docs/review/00_CANONICAL_RUN_ORDER_AND_NAMING.md): gravity, modal, ESM, MRSM,
linear time history, then nonlinear time history. Linear time history is a
cross-check, not a prerequisite of the nonlinear run, so it is *recommended*
and never blocks a stage. A stage is *blocked* only when a required earlier
stage has no saved run folder.

Status reads folder presence only. "Saved run" means that a stage folder holds
run content. It is not a solver PASS, not matched-identity evidence and not
engineering acceptance. Each stage's own Studio form checks model hashes.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

from components.inputs.output_layout import canonical_stage_folder, result_roots

_IGNORED_SUFFIXES = (".processing.json", ".log")


@dataclass(frozen=True)
class Step:
    """One ordered analysis stage and its prerequisites.

    [REF docs/source/components/model/analysis_sequence.py.md]
    """

    stage: str
    title: str
    requires: tuple = ()
    recommends: tuple = ()
    purpose: str = ""


SEQUENCE = (
    Step("GRAVITY", "Gravity (100% DL + 100% LL)", purpose="Load path, 32 physical supports, joint reactions."),
    Step("MODAL", "Modal", requires=("GRAVITY",), purpose="Periods, mass participation (at least 90%)."),
    Step("ESM", "Equivalent static (NBC 105:2025)", requires=("MODAL",), purpose="Base shear and storey forces."),
    Step("MRSM", "Response spectrum (NBC 105:2025)", requires=("MODAL",), recommends=("ESM",),
         purpose="Modal combination and scaling to the static base shear."),
    Step("LTHA", "Linear time history", requires=("MODAL",), recommends=("MRSM",),
         purpose="Cross-check of the paired records. Not a prerequisite of the nonlinear run."),
    Step("NLTHA", "Nonlinear time history", requires=("GRAVITY", "MODAL"), recommends=("LTHA",),
         purpose="Paired XY/YX records with P-Delta and the reviewed wall, frame and damper models."),
)
STAGES = tuple(step.stage for step in SEQUENCE)


def saved_runs(export_root, stage):
    """Count run entries in a stage's canonical or legacy folders without creating anything.

    [REF docs/source/components/model/analysis_sequence.py.md]
    """
    count = 0
    for root in result_roots(export_root, stages=(stage,), include_legacy=False):
        count += sum(1 for entry in Path(root).iterdir()
                     if not entry.name.startswith(".") and not entry.name.endswith(_IGNORED_SUFFIXES))
    return count


def model_setup(export_root):
    """Summarise the saved layout and wall-set modes bound to this export, read only.

    [REF docs/source/components/model/analysis_sequence.py.md]
    """
    from components.model import wall_sets

    root = Path(export_root)
    out = dict(layout="M0/source Storey 13 (no layout variant)", wall_sets="all NONLINEAR (none saved)")
    try:
        config = json.loads((root / "OpenSees_Complete_Model_Config_V118.json").read_bytes())
    except (OSError, ValueError):
        return out
    layout = config.get("outrigger_layout")
    if layout:
        where = ", ".join(str(level) for level in layout.get("storeys", [])) or "none"
        parts = [layout.get("variant", "Custom"), f"outrigger Storey {where}"]
        parts += [name for name, flag in (("belt", layout.get("belt")), ("cap", layout.get("cap")),
                                          ("damped (device review required)", layout.get("damped"))) if flag]
        out["layout"] = " · ".join(parts)
    record = root / wall_sets.FILENAME
    if record.is_file():
        try:
            saved = json.loads(record.read_bytes())
            if saved.get("model_data_sha256") == wall_sets.model_sha256(root):
                out["wall_sets"] = ", ".join(f"{name} ELASTIC × {row['factor']:g}"
                                             for name, row in saved.get("sets", {}).items()) or out["wall_sets"]
            else:
                out["wall_sets"] = "saved selection belongs to a different model; select again"
        except (OSError, ValueError, KeyError):
            out["wall_sets"] = "saved selection unreadable"
    return out


def plan(export_root):
    """Return ordered rows with saved-run counts, state and the next stage to run.

    States: ``SAVED`` (has run content), ``READY`` (required stages saved), ``BLOCKED`` (a required stage
    has no saved run). ``next`` is the first stage that is not SAVED and not BLOCKED.

    [REF docs/source/components/model/analysis_sequence.py.md]
    """
    counts = {stage: saved_runs(export_root, stage) for stage in STAGES}
    rows, next_stage = [], None
    for number, step in enumerate(SEQUENCE, 1):
        missing = [stage for stage in step.requires if not counts[stage]]
        state = "SAVED" if counts[step.stage] else "BLOCKED" if missing else "READY"
        if next_stage is None and state == "READY":
            next_stage = step.stage
        rows.append(dict(number=number, stage=step.stage, title=step.title, saved_runs=counts[step.stage],
                         state=state, needs=list(step.requires), blocked_by=missing,
                         recommended=[s for s in step.recommends if not counts[s]], purpose=step.purpose,
                         folder=canonical_stage_folder(step.stage)))
    return dict(rows=rows, next=next_stage, setup=model_setup(export_root))
