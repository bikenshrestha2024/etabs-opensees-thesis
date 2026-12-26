"""Elastic time history of every designed member, under both components of every linked earthquake pair (NBC 105:2025 §8).

    python -m components.linear_time_history.member_check "<layout folder>" [more layouts]

The solver of the load combinations gives the member forces of every mode. Each mode is then stepped through the full record with 5%
damping and the forces of all modes are added at the same instant, so axial force, shear and moments keep their signs and act together.
P-Delta is part of the modes. The earthquake part is divided by the ductility factor and joined with gravity, and the final sizes and bars
are checked as for the other load combinations.

[REF NBC105-2025 §3.2.3, printed p. 18 (the method may be used to verify a design); §8.1.1.2–8.1.1.5, printed p. 42; §8.1.3, printed pp. 42–43]
[REF docs/source/components/linear_time_history/member_check.py.md]
"""
from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path
import time
from typing import NamedTuple

import numpy as np

from components.nbc105.reinforcement_design import Actions

DAMPING = .05               # NBC 105:2025 §8.1.1.5, printed p. 42: not above 5%. The records are matched to the 5% spectrum
SEARCH_STEP_S = .02         # first search of the peaks; the fastest of 48 modes swings in 0.15 s
FOLDER, NAME = "MEMBER_CHECK", "Elastic_Member_Check"
MODES = "Elastic_Modes.npz"  # member forces of every mode: with a record they give the history of any member
COMPONENTS = ("P_kN", "V1_kN", "V2_kN", "T_kNm", "M1_kNm", "M2_kNm")


def _directions():
    """Straight directions in the space of the six section forces. The worst instant of a member lies at the far end of one of them."""
    rows = [dict(zip((0, 4, 5), v)) for v in itertools.product((-1, 0, 1), repeat=3) if any(v) and v > tuple(-x for x in v)]
    rows += [{1: 1}, {2: 1}, {3: 1}, {4: 1, 3: 1}, {4: 1, 3: -1}, {1: 1, 0: 1}, {1: 1, 0: -1}]
    return np.array([[row.get(c, 0) for c in range(6)] for row in rows], float)


DIRECTIONS = _directions()


class Basis(NamedTuple):
    """Modes with P-Delta. ``unit`` is the member force of a unit of each mode (mode x cut x ...). [REF docs/source/components/linear_time_history/member_check.py.md]"""
    omega: np.ndarray
    factors: np.ndarray     # direction x mode
    unit: np.ndarray
    phi: np.ndarray         # mode x floor x (ux, uy, turn)
    base: np.ndarray        # base shear of a unit of each mode, direction x mode


def with_pdelta(omega, factors, unit, phi, *, weight_kN, height_m, turn_m2):
    """Add the storey weights as P / h to modes that were solved without them.

    ``unit`` holds the member force of the inertia load of one mode. The weight above a storey pushes on its drift and on its turn, where
    ``turn_m2`` is the mean square distance of the weight from the floor centre. The modes are mass-normalised.
    [REF NBC105-2025 §8.1.1.2–8.1.1.3, printed p. 42]
    [REF docs/source/components/linear_time_history/member_check.py.md]
    """
    omega, factors, unit = (np.asarray(v, float) for v in (omega, factors, unit))
    above = np.cumsum(np.asarray(weight_kN, float)[::-1])[::-1] / np.asarray(height_m, float)
    drift = np.diff(np.concatenate([np.zeros_like(phi[:, :1]), phi], axis=1), axis=1)
    scaled = drift * np.sqrt(above[:, None] * np.stack([np.ones_like(above), np.ones_like(above), np.broadcast_to(turn_m2, above.shape)], 1))
    rows = scaled.reshape(len(omega), -1)
    values, vectors = np.linalg.eigh(np.diag(omega ** 2) - rows @ rows.T)
    if values[0] <= 0:
        raise ValueError("The building is unstable under P-Delta: the weight takes away more than the storey stiffness.")
    vectors = vectors * np.where(vectors[np.abs(vectors).argmax(0), np.arange(len(omega))] < 0, -1, 1)
    stiff = vectors * (omega ** 2)[:, None]
    return Basis(np.sqrt(values), factors @ vectors, np.tensordot(stiff.T, unit, 1), np.tensordot(vectors.T, phi, 1), factors @ stiff)


def modal_history(omega, factors, pair, dt, *, damping=DAMPING):
    """Displacement of every mode under both ground components together (time x mode), exact between samples.

    [REF docs/source/components/linear_time_history/member_check.py.md]
    """
    from components.nonlinear_time_history.window_study import exact_step

    step = exact_step(omega, dt, damping)
    ground = np.stack(pair, 1) @ factors                                    # time x mode
    a, b = step[:, :, :2], step[:, :, 2:]
    pushed = np.einsum("mij,tjm->tmi", b, np.stack([ground[:-1], np.diff(ground, axis=0)], 1))
    state, out = np.zeros((len(omega), 2)), np.zeros(ground.shape)
    for k, push in enumerate(pushed):
        state = a[:, :, 0] * state[:, :1] + a[:, :, 1] * state[:, 1:] + push
        out[k + 1] = state[:, 0]
    return out


def instants(modal, unit, *, every=1, block=48):
    """Section forces at the instants that can govern a member: (instant, member, end, component).

    For every member end the record is searched in ``DIRECTIONS``, both ways, first at each ``every``-th sample and then at all samples
    beside the peak that was found. The six forces of one row act together.
    [REF docs/source/components/linear_time_history/member_check.py.md]
    """
    modal = np.asarray(modal, "f4")
    shape, cuts = unit.shape[1:3], unit.reshape(len(unit), -1, 6)
    size = np.sqrt((np.square(cuts) * np.square(modal).mean(0)[:, None, None]).sum(0))
    size = np.where(size > 1e-9, size, np.inf)
    out = np.empty((2 * len(DIRECTIONS), cuts.shape[1], 6), "f4")
    coarse, beside = modal[::every].copy(), np.arange(1 - every, every)
    for first in range(0, cuts.shape[1], block):
        part = cuts[:, first:first + block]
        rows = np.einsum("krc,dc->krd", part / size[first:first + block], DIRECTIONS).astype("f4").reshape(len(unit), -1)
        history = rows.T @ coarse.T
        for k, sign in enumerate((1, -1)):
            at = (sign * history).argmax(1) * every
            if every > 1:
                near = np.clip(at[:, None] + beside, 0, len(modal) - 1)
                at = near[np.arange(len(at)), (sign * np.einsum("rwk,kr->rw", modal[near], rows)).argmax(1)]
            found = np.einsum("rdk,krc->drc", modal[at].reshape(part.shape[1], len(DIRECTIONS), -1), part, optimize=True)
            out[k * len(DIRECTIONS):(k + 1) * len(DIRECTIONS), first:first + block] = found
    return out.reshape(len(out), *shape, 6)


class HistoryActions(Actions):
    """Gravity and earthquake forces at single instants, in the form that the combination check reads.

    [REF docs/source/components/linear_time_history/member_check.py.md]
    """

    def __init__(self):
        self.adjacent = {}

    @classmethod
    def build(cls, frames, walls, *, gravity, quakes, ductility):
        """``gravity`` is [(name, member x end x component)], ``quakes`` is {event: instant x member x end x component}.

        [REF NBC105-2025 §8.1.3.2, printed p. 43: member actions of the elastic history are divided by the ULS ductility factor]
        """
        held, count = cls(), len(frames)
        held.frames, held.walls, held.names = list(frames), list(walls), []
        still, moving = [], []
        for event, quake in quakes.items():
            for name, load in gravity:
                still.append(np.broadcast_to(np.asarray(load, "f4"), quake.shape))
                moving.append(np.asarray(quake, "f4") / ductility)
                held.names += [f"{event} | {name}"] * len(quake)
        g, e = np.concatenate(still), np.concatenate(moving)
        held.signed = [True] * len(g)
        held.frame_g, held.frame_e, held.wall_g, held.wall_e = g[:, :count], e[:, :count], g[:, count:], e[:, count:]
        return held

    def sets(self, which, index, components, *, at=None, factor=1.):
        """Forces at both ends, each instant with its own signs. [REF docs/source/components/linear_time_history/member_check.py.md]"""
        g, e = (self.frame_g, self.frame_e) if which == "frame" else (self.wall_g, self.wall_e)
        values = g[:, index][..., components] + factor * e[:, index][..., components]
        if at is not None:
            values = values[:, :1] * (1 - at) + values[:, 1:] * at
        return values.reshape(-1, len(components)).astype(float), np.repeat(np.arange(len(values)), values.shape[1])


def deciding(uses):
    """Mean of more than 7 records, else the largest, for each member (member x record).

    [REF NBC105-2025 §8.1.3, printed pp. 42–43]
    """
    from components.nonlinear_time_history.record_demands import MEAN_ABOVE

    return uses.mean(1) if uses.shape[1] > MEAN_ABOVE else uses.max(1)


def storey_drift(modal, phi, *, height_m, corners_m):
    """Largest drift of the floor corners in every storey: {"X": ..., "Y": ...}. ``corners_m`` are measured from the floor centre.

    [REF NBC105-2025 §8.1.3.1, printed p. 43]
    """
    found = {"X": [], "Y": []}
    for k, height in enumerate(height_m):
        change = phi[:, k] - (phi[:, k - 1] if k else 0)
        x, y = np.asarray(corners_m[k], float).T
        found["X"].append(np.abs(modal @ (change[:, :1] - change[:, 2:] * y)).max() / height)
        found["Y"].append(np.abs(modal @ (change[:, 1:2] + change[:, 2:] * x)).max() / height)
    return {axis: np.array(v) for axis, v in found.items()}


def _records(case):
    from components.inputs.records import _read_peer_text_record
    from components.nbc105.constants import GRAVITY_M_S2
    from components.ui.opensees_studio_inputs import linked_gui_pairs

    for row in linked_gui_pairs(case):
        read = [_read_peer_text_record(row[key + "_path"], expected_sha256=row[key + "_sha256"])[:3] for key in "xy"]
        if abs(read[0][1] - read[1][1]) > 1e-9:
            raise ValueError(f"The two components of {row['pair_id']} have different time steps.")
        count = min(len(r[0]) for r in read)
        yield row["pair_id"], [np.asarray(r[0][:count], float) * (GRAVITY_M_S2 if str(r[2]) == "g" else 1.) for r in read], read[0][1]


def save_basis(path, found, model_sha256):
    """Keep the member forces of gravity and of every mode in one compressed file. [REF docs/source/components/linear_time_history/member_check.py.md]"""
    names = dict(model_sha256=model_sha256, coupling_beam_basis=found.get("coupling_beam_basis", "SHELL"), wall_concrete=found.get("wall_concrete"),
                 modes_asked=int(found["modes_asked"]), gravity=list(found["gravity"]), frames=found["frames"], dampers_left_out=int(found["dampers_left_out"]),
                 walls=[{k: v for k, v in w.items() if isinstance(v, (str, int, float))} for w in found["walls"]])
    np.savez_compressed(path, names=json.dumps(names), gravity=np.asarray(list(found["gravity"].values()), "f4"),
                        **{k: np.asarray(found[k], "f4") for k in ("unit", "residual")},
                        **{k: np.asarray(found[k]) for k in ("omega", "factors", "phi", "mass_t", "weight_kN", "height_m", "turn_m2", "corners_m")})


def read_basis(path):
    """The saved modes as one dictionary. [REF docs/source/components/linear_time_history/member_check.py.md]"""
    with np.load(path, allow_pickle=False) as data:
        found = {k: data[k] for k in data.files}
    names = json.loads(str(found.pop("names")))
    return found | names | dict(gravity=dict(zip(names["gravity"], found["gravity"])))


def _modes(found):
    return with_pdelta(found["omega"], found["factors"], found["unit"], found["phi"], weight_kN=found["weight_kN"],
                       height_m=found["height_m"], turn_m2=found["turn_m2"])


def saved_basis(root, model_sha256):
    """Newest saved modes of this exact model with the coupling beams it has now, or None. [REF docs/source/components/linear_time_history/member_check.py.md]"""
    from components.inputs.output_contract import canonical_stage_folder
    from components.model.lintel_beam_hinge import linear_coupling_beams
    from components.nonlinear_time_history import wall_steel_plates

    now, concrete = linear_coupling_beams(root), wall_steel_plates.concrete_basis(root)
    for path in sorted((Path(root) / canonical_stage_folder("LTHA") / FOLDER).glob(f"*/{MODES}"), reverse=True):
        found = read_basis(path)
        same_beams = now is None or found.get("coupling_beam_basis", "SHELL") == now
        if found["model_sha256"] == model_sha256 and same_beams and concrete in (None, found.get("wall_concrete")):
            return found
    return None


def member_history(found, member, pair, dt, *, damping=DAMPING):
    """All six earthquake forces at both ends of one member at every sample of a record: one array (time, end, component) for each of its parts.

    The values are elastic, before the division by the ductility factor. Gravity is not in them.
    [REF docs/source/components/linear_time_history/member_check.py.md]
    """
    names = [str(f["object"]) for f in found["frames"]] + [w["member"] for w in found["walls"]]
    basis = _modes(found)
    modal, push = modal_history(basis.omega, basis.factors, pair, dt, damping=damping), -np.stack(pair, 1)
    places = [k for k, name in enumerate(names) if name == str(member)]
    if not places:
        raise ValueError(f"{member} is no member of this model.")
    return [np.tensordot(modal, basis.unit[:, k], 1) + np.tensordot(push, found["residual"][:, k], 1) for k in places]


def _quakes(case, basis, residual, *, damping=DAMPING):
    """(event, modal history, ground push, time step, governing instants of the listed members) of every linked pair."""
    unit = np.concatenate([basis.unit, residual])
    for event, pair, dt in _records(case):
        modal, push = modal_history(basis.omega, basis.factors, pair, dt, damping=damping), -np.stack(pair, 1)
        yield event, modal, push, dt, instants(np.hstack([modal, push]), unit, every=max(1, round(SEARCH_STEP_S / dt)))


class PierHistory:
    """Use of a wall pier with trial bars under all records, for ``design_walls``. [REF docs/source/components/linear_time_history/member_check.py.md]"""

    def __init__(self, actions, events):
        owner = np.array([name.split(" | ")[0] for name in actions.names])
        self.actions, self.own, self.places = actions, [np.flatnonzero(owner == event) for event in events], {}
        for k, wall in enumerate(actions.walls):
            self.places.setdefault(wall["member"], []).append(k)

    def __call__(self, row):
        from components.nbc105.combination_checks import pier_uses

        uses = pier_uses(row, self.actions, self.places[row["pier"]])
        return float(deciding(np.array([[uses[at].max() for at in self.own]]))[0])


def pier_history(case):
    """The use of every wall pier with trial bars under all records, or None when no modes are saved for this model.

    [REF NBC105-2025 §8.1.3, printed pp. 42–43; docs/source/components/linear_time_history/member_check.py.md]
    """
    found = saved_basis(case.root, case.model_sha256)
    if found is None:
        return None
    basis, count = _modes(found), len(found["frames"])
    at = [k for k, wall in enumerate(found["walls"]) if wall["kind"] == "PIER"]
    keep = [count + k for k in at]
    quakes = {event: rows for event, *_, rows in _quakes(case, basis._replace(unit=basis.unit[:, keep]), found["residual"][:, keep])}
    actions = HistoryActions.build([], [found["walls"][k] for k in at], gravity=[(n, g[keep]) for n, g in found["gravity"].items()],
                                   quakes=quakes, ductility=_site(case)["rmu"])
    return PierHistory(actions, list(quakes))


def _site(case):
    """Site and wall areas of the saved spectrum combinations, so that both checks stand on the same inputs."""
    from components.nbc105.linear_foundation_combinations import SITE_KEYS
    from components.nbc105.linear_combination_schedule import FOUNDATION_RECEIPT
    from components.nbc105.reinforcement_design import combination_folders

    folders = combination_folders(case.root, case.model_sha256)
    card = json.loads((folders[next(n for n in sorted(folders) if n.startswith("MRSM"))] / FOUNDATION_RECEIPT).read_bytes())
    area = card["wall"]["aw_candidate_m2"]
    return {k: card["site"][k] for k in SITE_KEYS} | {"aw_x_m2": area["X"], "aw_y_m2": area["Y"]}


def _peaks(frames, walls, quakes):
    """Smallest and largest earthquake force of every member end: the mean of the records and the largest record."""
    low, high = (np.stack([getattr(np, f)(q, axis=0) for q in quakes.values()]) for f in ("min", "max"))
    names = [(str(f["object"]), f["category"], f["tag"]) for f in frames] + [(w["member"], w["kind"], "") for w in walls]
    for k, (member, kind, tag) in enumerate(names):
        for end in (0, 1):
            row = dict(member=member, kind=kind, tag=tag, end="IJ"[end])
            for c, name in enumerate(COMPONENTS):
                row |= {f"{name}_min_mean": low[:, k, end, c].mean(), f"{name}_max_mean": high[:, k, end, c].mean(),
                        f"{name}_largest": max(high[:, k, end, c].max(), -low[:, k, end, c].min())}
            yield row


def run(export, *, modes=48, damping=DAMPING):
    """Check one layout and save its tables in ``06_LINEAR_TIME_HISTORY``. [REF docs/source/components/linear_time_history/member_check.py.md]"""
    from components.inputs.output_contract import atomic_json, canonical_stage_folder, write_table
    from components.nbc105 import combination_checks as checks
    from components.nbc105.linear_foundation_combinations import modal_member_basis
    from components.nbc105.reinforcement_design import latest_design
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
    from components.ui.opensees_studio_case import load_case

    begun, case = time.perf_counter(), load_case(export)
    saved = latest_design(case.root, case.model_sha256)
    if saved is None:
        raise ValueError("Design the reinforcement of this layout first.")
    design, site = json.loads(saved.read_bytes()), _site(case)
    found = saved_basis(case.root, case.model_sha256)
    fresh = found is None or found["modes_asked"] != modes
    if fresh:
        found = modal_member_basis(case.root, modes=modes, site=site) | dict(modes_asked=modes)
    basis = _modes(found)
    omitted = found["mass_t"] - np.square(found["factors"]).sum(1)
    quakes, drifts, shears = {}, {}, {}
    for event, modal, push, dt, quakes[event] in _quakes(case, basis, found["residual"], damping=damping):
        drifts[event] = storey_drift(modal, basis.phi, height_m=found["height_m"], corners_m=found["corners_m"])
        shears[event] = np.abs(modal @ basis.base.T + push * omitted).max(0)
        print(f"[LTHA] {event}: {len(modal) * dt:.0f} s, elastic base shear X {shears[event][0]:,.0f} kN, Y {shears[event][1]:,.0f} kN, "
              f"drift X {100 * drifts[event]['X'].max():.2f}% Y {100 * drifts[event]['Y'].max():.2f}%", flush=True)
    actions = HistoryActions.build(found["frames"], found["walls"], gravity=list(found["gravity"].items()), quakes=quakes, ductility=site["rmu"])
    place = {int(row["tag"]) - FRAME_SOLVER_TAG_BASE: at for at, row in enumerate(actions.frames)}
    events, owner = list(quakes), np.array([name.split(" | ")[0] for name in actions.names])
    levels, rows, members = checks._levels(case.payload), [], []
    for group, (listed, uses) in checks.member_uses(case.payload, design, actions, place).items():
        each = np.stack([uses[:, owner == event].max(1) for event in events], 1)
        value = deciding(each)
        worst, passed = int(value.argmax()), int((value <= 1 + 1e-9).sum())
        for row, use, own in zip(listed, value, each):
            members.append(dict(group=checks.GROUPS[group], member=str(row[checks.MEMBER[group]]), z_m=row["z_m"], storey=checks.storey(group, row["z_m"], levels),
                                use=use, largest=own.max(), record=events[int(own.argmax())], **dict(zip(events, own))))
        rows.append(dict(group=checks.GROUPS[group], checked=len(listed), passed=passed, highest_use=float(value[worst]), member=str(listed[worst][checks.MEMBER[group]]),
                         storey=checks.storey(group, listed[worst]["z_m"], levels), largest_record_use=float(each.max()), over_in_a_record=int((each.max(1) > 1 + 1e-9).sum()),
                         result="PASS" if passed == len(listed) else "FAIL"))
    drift = {axis: deciding(np.stack([d[axis] for d in drifts.values()], 1)) for axis in "XY"}
    out = Path(case.root) / canonical_stage_folder("LTHA") / FOLDER / time.strftime("%Y%m%d_%H%M%S")
    out.mkdir(parents=True)
    if fresh:
        save_basis(out / MODES, found, case.model_sha256)
    write_table(out / f"{NAME}.csv", rows, columns=tuple(rows[0]))
    write_table(out / "Elastic_Member_Use.csv", members, columns=tuple(members[0]))
    peaks = list(_peaks(actions.frames, actions.walls, quakes))
    write_table(out / "Elastic_Member_Peaks.csv", peaks, columns=tuple(peaks[0]))
    storeys = [dict(storey=k + 1, drift_X=drift["X"][k], drift_Y=drift["Y"][k], **{f"{e}_{a}": drifts[e][a][k] for e in events for a in "XY"}) for k in range(len(levels))]
    write_table(out / "Elastic_Storey_Drift.csv", storeys, columns=tuple(storeys[0]))
    atomic_json(out / f"{NAME}.json", dict(
        model_sha256=case.model_sha256, design=saved.parent.name, approved=False, orientation="XY", records=events, damping=damping, modes=modes,
        ductility_factor=site["rmu"], period_s=[float(2 * np.pi / w) for w in basis.omega[:3]], period_without_pdelta_s=[float(2 * np.pi / w) for w in found["omega"][:3]],
        base_shear_kN={e: dict(X=float(v[0]), Y=float(v[1])) for e, v in shears.items()}, drift={a: float(drift[a].max()) for a in "XY"}, rows=rows,
        dampers="Not in the elastic model: their force depends on speed" if found["dampers_left_out"] else "None in this layout", clause="8.1.3", seconds=time.perf_counter() - begun))
    for row in rows:
        print(f"[RESULT] LTHA {row['group']}: {row['passed']} of {row['checked']} pass · highest use {row['highest_use']:.3f} ({row['member']}, storey {row['storey']})", flush=True)
    print(f"[RESULT] LTHA storey drift X {100 * drift['X'].max():.2f}% · Y {100 * drift['Y'].max():.2f}%\n[OUTPUT] {out}", flush=True)
    return out, rows


def latest(root, model_sha256):
    """Newest saved check of this exact model, or None. [REF docs/source/components/linear_time_history/member_check.py.md]"""
    from components.inputs.output_contract import canonical_stage_folder

    for path in sorted((Path(root) / canonical_stage_folder("LTHA") / FOLDER).glob(f"*/{NAME}.json"), reverse=True):
        data = json.loads(path.read_bytes())
        if data["model_sha256"] == model_sha256:
            return data
    return None


def main(argv=None):
    """[REF docs/source/components/linear_time_history/member_check.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("export", type=Path, nargs="+")
    good = True
    for export in parser.parse_args(argv).export:
        print("[LAYOUT]", export.name, flush=True)
        good &= all(row["result"] == "PASS" for row in run(export)[1])
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
