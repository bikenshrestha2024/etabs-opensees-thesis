"""Native section actions for the ESM and MRSM result viewers."""

from pathlib import Path

import numpy as np


MEMBER_ACTIONS = "Native_Member_Actions.csv"
MEMBER_ENVELOPES = "Native_Member_Component_Envelopes.csv"
MEMBER_COMPONENTS = ("P_kN", "Vy_kN", "Vz_kN", "T_kNm", "My_kNm", "Mz_kNm")
SIGNED_SCOPE = "CONCURRENT_SIGNED_STATIC_ACTIONS"
ENVELOPE_SCOPE = "CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT"


def frame_targets(model_data):
    """Select built RC frame segments with their original ETABS station data.

    [REF docs/source/components/nbc105/linear_foundation_combinations.py.md]
    """
    return [
        (tag, frame)
        for tag, frame in enumerate(model_data.get("frames", ()), 100001)
        if frame["category"] in ("BEAM", "COLUMN")
    ]


def local_end_actions(ops, targets):
    """Read finite native local resisting actions at both ends of each segment.

    [REF docs/source/components/shared/response_recorders.py.md]
    """
    result = np.asarray(
        [ops.eleResponse(tag, "localForce") for tag, _ in targets], dtype=float
    )
    if result.shape != (len(targets), 12) or not np.isfinite(result).all():
        raise ValueError(
            "OpenSees did not return finite local end actions for every RC frame segment."
        )
    return result


def member_rows(case, targets, actions, envelopes=None):
    """Report section actions on positive cut faces at the two native stations.

    [REF docs/source/components/nbc105/linear_foundation_combinations.py.md]
    A signed static result can be paired with a component envelope for the
    combination viewer. Seismic-only envelopes use zero signed actions.
    """
    for index, ((tag, frame), values) in enumerate(zip(targets, actions, strict=True)):
        section = np.concatenate((-values[:6], values[6:]))
        scope = SIGNED_SCOPE
        if envelopes is not None:
            section += envelopes[index]
            scope = ENVELOPE_SCOPE
        for end, station, cut in (
            ("I+", frame["start"], section[:6]),
            ("J-", frame["end"], section[6:]),
        ):
            yield dict(
                combination=case,
                object=frame["object"],
                tag=tag,
                category=frame["category"],
                section=frame["properties"]["section"],
                station_m=station,
                cut=end,
                scope=scope,
                **dict(zip(MEMBER_COMPONENTS, cut, strict=True)),
            )


def member_table_name(name):
    """Recognize a member CSV for one case or a saved design combination.

    [REF docs/source/components/ui/opensees_studio_native.py.md]
    """
    path = Path(name)
    stems = (Path(MEMBER_ACTIONS).stem, Path(MEMBER_ENVELOPES).stem)
    return path.suffix == ".csv" and any(
        path.stem == stem or path.stem.startswith(stem + "_") for stem in stems
    )
