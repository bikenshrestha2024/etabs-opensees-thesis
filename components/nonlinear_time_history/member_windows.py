"""Find when every member type reaches its largest demand in each earthquake, and the shortest interval that shows it.

    python -m components.nonlinear_time_history.member_windows modes "<folder with M0 to M6>" "<work folder>" --name Tower4000
    python -m components.nonlinear_time_history.member_windows find "<work folder>" --records "<layout folder with linked pairs>"
    python -m components.nonlinear_time_history.member_windows_report "<work folder>/runs" "<new report folder>" --records "<same folder>"

The solver gives the force of every member and the stretch of every damper leg for each mode, with P-Delta. Each pair is then run in
both orders, with both components together: A in X with B in Y (XY) and the reverse (YX). The dampers push back on the modes with their
own law, a spring in line with F = Cd |v|^alpha. A trial starts from rest at its first second, as a nonlinear run does.

The first six modes lose stiffness as the storeys drift, as the nonlinear runs of this project showed. Single members do not yield or
break here. The study says when to look. It gives no force for a design and is no check of NBC 105:2025 §9.3, printed pp. 45–48.
[REF docs/source/components/nonlinear_time_history/member_windows.py.md]
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import NamedTuple

import numpy as np

DAMPING = .025
STEP_S, FREE_STEP_S, KEEP_S = .0025, .01, .01       # step with dampers, step without, time between saved states
HIGH = .90                                          # another moment is named when it reaches this part of the largest one
APART_S = 1.0
# Stiffness loss, fitted to nonlinear runs of this project: seven earthquakes on M1 with released beams (match with the roof motion 0.98 to 0.99,
# with the base shear 0.93 to 0.95) and the full Kobe record on M0 to M6 (0.91 to 0.95). Without it the match falls to 0.05 to 0.7.
BEND_DRIFT, AFTER, UNLOAD, SOFT_MODES = .001, .5, .15, 6
# First periods against the linear model, and the storey drift at the bend. The nonlinear M2 of 4.0 m storeys starts at 1.03.
CASES = dict(expected=(1.03, BEND_DRIFT), stiffer=(.95, .0014), softer=(1.12, .0008))
BANDS = 5                                           # parts of the height that must each be shown by an interval
LENGTHS_S = np.arange(3, 16.01, .5)
SEARCH_STEP_S = .5
MOST_STARTS = 60
LONG_S = 100.0                                      # longer records are saved at every second state


class Tower(NamedTuple):
    """One layout in its modes. Member forces belong to a modal displacement of 1. [REF docs/source/components/nonlinear_time_history/member_windows.py.md]"""
    omega: np.ndarray
    factors: np.ndarray         # direction x mode
    unit: np.ndarray            # mode x member x end x force
    residual: np.ndarray        # direction x member x end x force, for the modes left out
    phi: np.ndarray             # mode x floor x (ux, uy, turn)
    base: np.ndarray            # direction x mode
    leg_shape: np.ndarray       # mode x leg, stretch of a damper leg
    leg_residual: np.ndarray    # direction x leg
    leg_local: np.ndarray       # leg x leg, m/kN, give of the frame at the dampers that the modes do not hold
    pull: np.ndarray            # leg x member x end x force under 1 kN in a leg, less what the modes hold


class Softening(NamedTuple):
    """How the slow modes lose stiffness. ``limit`` is the modal displacement where cracking and yielding begin, one for each softened mode.

    [REF docs/source/components/nonlinear_time_history/member_windows.py.md]
    """
    modes: np.ndarray           # which modes soften
    limit: np.ndarray           # modal displacement at the bend of the curve
    after: float                # stiffness beyond the bend as a part of the first stiffness
    unload: float               # power of (limit / largest displacement) for the unloading stiffness


def softening(tower, found, *, drift=BEND_DRIFT, after=AFTER, unload=UNLOAD, modes=SOFT_MODES):
    """The slow modes bend where their own largest storey drift at a corner reaches ``drift``.

    [REF docs/source/components/nonlinear_time_history/member_windows.py.md]
    """
    shape, corners = tower.phi[:modes], np.asarray(found["corners_m"], float)
    x = shape[:, :, None, 0] - shape[:, :, None, 2] * corners[None, :, :, 1]
    y = shape[:, :, None, 1] + shape[:, :, None, 2] * corners[None, :, :, 0]
    tall = np.asarray(found["height_m"], float)[None, :, None]
    most = np.max([np.abs(np.diff(v, axis=1, prepend=0) / tall).max((1, 2)) for v in (x, y)], 0)
    return Softening(np.arange(len(shape)), drift / most, after, unload)


class Response(NamedTuple):
    """Saved states: time, then time x start x (mode, direction or leg). [REF docs/source/components/nonlinear_time_history/member_windows.py.md]"""
    time: np.ndarray
    modal: np.ndarray           # displacement of each mode
    strength: np.ndarray        # force of each mode, as the displacement that would give it without softening
    push: np.ndarray            # minus the ground acceleration
    force: np.ndarray
    stroke: np.ndarray
    speed: np.ndarray


class _Peaks:
    """Force of softened modes that aim at their largest earlier displacement (Clough), side by side for all starts."""

    def __init__(self, shape, soft):
        self.soft, self.u, self.f = soft, np.zeros(shape), np.zeros(shape)
        self.far = np.broadcast_to(soft.limit, (2, *shape)).copy()             # largest displacement so far, towards plus and minus

    def curve(self, size):
        return np.where(size <= self.soft.limit, size, self.soft.limit + self.soft.after * (size - self.soft.limit))

    def move(self, u):
        """Force after the displacement goes to ``u`` in a straight line."""
        step = u - self.u
        up = step >= 0
        far = np.where(up, self.far[0], self.far[1])
        sign = np.where(up, 1.0, -1.0)
        back = (self.soft.limit / np.maximum(*self.far)) ** self.soft.unload    # unloading stiffness
        falling = self.f * step < 0
        to_zero = np.where(falling, -self.f / back, 0.0)
        still = falling & (np.abs(step) <= np.abs(to_zero))
        at = self.u + np.where(falling, to_zero, 0.0)                           # where the climb to the earlier peak begins
        f0 = np.where(falling, 0.0, self.f)
        gap = sign * far - at
        climb = f0 + (sign * self.curve(far) - f0) * np.divide(u - at, gap, out=np.ones_like(u), where=np.abs(gap) > 1e-15)
        beyond = sign * u >= far
        self.f = np.where(still, self.f + back * step, np.where(beyond, sign * self.curve(np.abs(u)), climb))
        self.u = u
        self.far = np.stack([np.maximum(self.far[0], u), np.maximum(self.far[1], -u)])
        return self.f


def respond(tower, pair, dt, starts, steps, *, damping=DAMPING, law=None, soft=None, keep_s=KEEP_S):
    """Run ``steps`` samples from rest at every start sample, all starts side by side.

    A damper leg is a spring K in line with a piston, F = Cd |v|^alpha. The piston speed follows from the force, so the
    law stays smooth at zero speed. With ``soft`` the slow modes lose stiffness and aim at their earlier peaks. Every step is guessed and then corrected with the force at its end (Heun).
    [REF docs/source/components/nonlinear_time_history/member_windows.py.md]
    """
    from components.nonlinear_time_history.window_study import exact_step

    starts, legs, modes = np.asarray(starts, int), tower.leg_shape.shape[1], len(tower.omega)
    split = max(1, int(np.ceil(dt / (STEP_S if legs or soft else FREE_STEP_S) - 1e-9)))
    h, keep = dt / split, max(1, round(keep_s * split / dt))
    a = exact_step(tower.omega, h, damping)
    ground = np.vstack([np.stack([np.asarray(p, float) for p in pair], 1), np.zeros((steps + 2, 2))])
    u, v = np.zeros((2, len(starts), modes))
    x, force = np.zeros((2, len(starts), legs))
    bent = _Peaks((len(starts), len(soft.modes)), soft) if soft else None
    square = tower.omega[soft.modes] ** 2 if soft else None
    if legs:
        stiff = np.linalg.inv(tower.leg_local + np.eye(legs) / law["K"])
        power = 1 / law["alpha"]
        speed = lambda f: np.sign(f) * (np.abs(f) / law["Cd"]) ** power
        leg_force = lambda u, x, g: (u @ tower.leg_shape - g @ tower.leg_residual - x) @ stiff
        back = tower.leg_shape.T
    out = [[] for _ in range(6)]

    def save(g):
        strength = u
        if soft:
            strength = u.copy()
            strength[:, soft.modes] = bent.f
        for held, value in zip(out, (u, strength, -g, force, x, speed(force) if legs else force)):
            held.append(np.array(value, "f4"))

    now = ground[starts]
    save(now)
    for k in range(steps * split):
        sample, part = divmod(k + 1, split)
        low = ground[starts + sample]
        then = low if part == 0 else low + (ground[starts + sample + 1] - low) * (part / split)
        load, change = now @ tower.factors, (then - now) @ tower.factors
        if soft:                                                        # the force that a softened mode has lost pushes it on
            lost = square * (bent.f - bent.u)
            load[:, soft.modes] += lost
        if legs:
            load, moved, rate = load + force @ back, change, speed(force)
            for _ in range(2):                                          # guess, then once more with the force at the end of the step
                u1 = a[:, 0, 0] * u + a[:, 0, 1] * v + a[:, 0, 2] * load + a[:, 0, 3] * moved
                x1 = x + h * rate
                f1 = leg_force(u1, x1, then)
                rate = .5 * (speed(force) + speed(f1))
                moved = change + (f1 - force) @ back
            u1 = a[:, 0, 0] * u + a[:, 0, 1] * v + a[:, 0, 2] * load + a[:, 0, 3] * moved
            v = a[:, 1, 0] * u + a[:, 1, 1] * v + a[:, 1, 2] * load + a[:, 1, 3] * moved
            u, x = u1, x + h * rate
            force = leg_force(u, x, then)
        else:
            u, v = (a[:, i, 0] * u + a[:, i, 1] * v + a[:, i, 2] * load + a[:, i, 3] * change for i in (0, 1))
        if soft:
            bent.move(u[:, soft.modes])
        now = then
        if (k + 1) % keep == 0:
            save(now)
    return Response(np.arange(len(out[0])) * h * keep, *(np.stack(held) for held in out))


class Demands(NamedTuple):
    """Rows that turn saved states into member demands. [REF docs/source/components/nonlinear_time_history/member_windows.py.md]"""
    rows: np.ndarray            # row x (modes, 2 ground directions, legs)
    owner: np.ndarray           # demand of each row, rows of one demand follow each other
    square: np.ndarray          # demand: True for the length of a vector, False for the largest absolute row
    action: list                # demand: name of the action
    member: list
    storey: np.ndarray


ACTIONS = ("Base shear X", "Base shear Y", "Storey drift X", "Storey drift Y", "Beam moment", "Beam shear", "Column axial force", "Column moment", "Column shear",
           "Column axial force and both moments", "Wall shear and plate", "Wall axial force and moment", "Coupling beam shear", "Coupling beam moment", "Steel brace force",
           "Damper force", "Damper stroke")
P, V1, V2, T, M1, M2 = range(6)


def demand_rows(tower, frames, walls, floors_m, corners_m, *, column_m):
    """All demands of one layout. ``frames`` hold object, category and z_m, ``walls`` the wall cuts.

    [REF docs/source/components/nonlinear_time_history/member_windows.py.md]
    """
    modes, count = len(tower.omega), tower.leg_shape.shape[1]
    every = np.concatenate([tower.unit, tower.residual, tower.pull]).astype("f4")               # (modes, ground, legs) x member x end x force
    rows, square, action, member, storey = [], [], [], [], []
    height = np.asarray(floors_m, float)
    level = lambda z: int(np.clip(np.searchsorted(height, z - .01) + 1, 1, len(height)))

    def add(name, who, at, block, vector):
        rows.append(np.asarray(block, "f4")), square.append(vector), action.append(name), member.append(who), storey.append(at)

    zero = np.zeros((2, 2 + count))
    for k, axis in enumerate("XY"):
        add(f"Base shear {axis}", "base", 1, [np.r_[tower.base[k], zero[0]]], False)
    for k in range(len(height)):
        change, tall = (tower.phi[:, k] - (tower.phi[:, k - 1] if k else 0)), height[k] - (height[k - 1] if k else 0)
        x, y = np.asarray(corners_m[k], float).T
        for j, (axis, arm) in enumerate((("X", -y), ("Y", x))):
            add(f"Storey drift {axis}", f"storey {k + 1}", k + 1, [np.r_[(change[:, j] + change[:, 2] * a) / tall, zero[0]] for a in arm], False)
    for k, frame in enumerate(frames):
        name, at = str(frame["object"]), level(frame["z_m"])
        for end in (0, 1):
            f = every[:, k, end].T
            if frame["category"] == "BEAM":
                add("Beam moment", name, at, f[[M1, M2]], True), add("Beam shear", name, at, f[[V1, V2]], True)
            elif frame["category"] == "COLUMN":
                add("Column axial force", name, at, f[[P]], False) if end == 0 else None
                add("Column moment", name, at, f[[M1, M2]], True), add("Column shear", name, at, f[[V1, V2]], True)
                edge = 6 / column_m ** 3
                add("Column axial force and both moments", name, at, [f[P] / column_m ** 2 + edge * (i * f[M1] + j * f[M2]) for i in (1, -1) for j in (1, -1)], False)
            elif frame["category"] == "BRACE" and end == 0:
                add("Steel brace force", name, at, f[[P]], False)
    for k, wall in enumerate(walls, len(frames)):
        at, area = level(wall["z_high_m"]), wall["length_m"] * wall["thickness_m"]
        for end in (0, 1):
            f = every[:, k, end].T
            strong = max((M1, M2), key=lambda c: np.abs(f[c]).sum())
            if wall["kind"] == "PIER":
                bend = 6 * f[strong] / (area * wall["length_m"])
                add("Wall shear and plate", wall["member"], at, f[[V1, V2]], True)
                add("Wall axial force and moment", wall["member"], at, [f[P] / area + bend, f[P] / area - bend], False)
            else:
                add("Coupling beam shear", wall["member"], at, f[[V1, V2]], True), add("Coupling beam moment", wall["member"], at, f[[M1, M2]], True)
    return Demands(np.concatenate(rows), np.repeat(np.arange(len(rows)), [len(r) for r in rows]), np.array(square), action, member, np.array(storey))


def largest(demands, found, legs=(), *, only=None, block=600):
    """Largest demand so far, time x start x demand is reduced to (value, sample) for each start and demand.

    ``only`` keeps some demands. Damper force and stroke come straight from the saved states, one demand for each leg.
    [REF docs/source/components/nonlinear_time_history/member_windows.py.md]
    """
    values, samples = [], []
    for part in histories(demands, found, legs, only=only, block=block):
        at = part.argmax(0)
        samples.append(at), values.append(np.take_along_axis(part, at[None], 0)[0])
    return np.concatenate(values, 1), np.concatenate(samples, 1)


def histories(demands, found, legs=(), *, only=None, block=600):
    """Absolute demand at every saved state in blocks: time x start x demand. [REF docs/source/components/nonlinear_time_history/member_windows.py.md]"""
    shape = found.modal.shape[:2]
    acting, moving = (np.concatenate([v, found.push, found.force], 2).reshape(-1, v.shape[2] + 2 + found.force.shape[2]) for v in (found.strength, found.modal))
    count = len(demands.action)
    wanted = np.arange(count + 2 * len(legs)) if only is None else np.asarray(only)
    first = np.searchsorted(demands.owner, np.arange(count + 1))
    linear = wanted[wanted < count]
    drift = np.array([a.startswith("Storey drift") for a in demands.action])[linear]
    turns = np.flatnonzero(np.diff(drift)) + 1
    for low, high in zip(cuts := sorted({*range(0, len(linear), block), *turns}), [*cuts[1:], len(linear)]):
        chosen, flat = linear[low:high], moving if drift[low] else acting        # a softened mode keeps its movement and loses force
        index = np.concatenate([np.arange(first[c], first[c + 1]) for c in chosen])
        cut = np.r_[0, np.cumsum(first[chosen + 1] - first[chosen])][:-1]
        raw = flat @ demands.rows[index].T
        out = np.where(demands.square[chosen], np.sqrt(np.add.reduceat(raw * raw, cut, 1)), np.maximum.reduceat(np.abs(raw), cut, 1))
        yield out.reshape(*shape, -1)
    for k, values in enumerate((found.force, found.stroke)):
        legs_here = wanted[(wanted >= count + k * len(legs)) & (wanted < count + (k + 1) * len(legs))] - count - k * len(legs)
        if len(legs_here):
            yield np.abs(values[..., legs_here])


def moments(time, use, *, high=HIGH, apart_s=APART_S):
    """Peak time, peak value and the other high moments of every column of ``use`` (time x demand).

    [REF docs/source/components/nonlinear_time_history/member_windows.py.md]
    """
    from scipy.signal import find_peaks

    at, others = use.argmax(0), []
    for k, first in enumerate(at):
        peaks, _ = find_peaks(use[:, k], height=high * use[first, k])
        kept = [first]
        for p in sorted(peaks, key=lambda p: -use[p, k]):
            if all(abs(time[p] - time[q]) >= apart_s for q in kept):
                kept.append(p)
        others.append([float(time[p]) for p in kept[1:]])
    return dict(peak_s=time[at], value=use[at, np.arange(use.shape[1])], others_s=others)


def labels(demands, legs):
    """Action, member and storey of every demand, the dampers last. [REF docs/source/components/nonlinear_time_history/member_windows.py.md]"""
    count = len(legs)
    return (np.array(list(demands.action) + ["Damper force"] * count + ["Damper stroke"] * count),
            np.array([str(x) for x in demands.member] + [f"leg {k + 1}" for k in range(count)] * 2), np.r_[demands.storey, legs, legs].astype(int))


def _bands(storey, bands):
    return (np.asarray(storey) - 1) * bands // max(25, int(np.max(storey)))


def leaders(values, action, storey, *, bands=BANDS, top=2):
    """The largest demands of every action in every part of the height, in rising order. [REF docs/source/components/nonlinear_time_history/member_windows.py.md]"""
    action, part, kept = np.asarray(action), _bands(storey, bands), []
    for name in dict.fromkeys(action.tolist()):
        for b in np.unique(part[action == name]):
            here = np.flatnonzero((action == name) & (part == b))
            kept.extend(here[np.argsort(-np.asarray(values)[here])[:top]])
    return np.sort(kept)


def shares(tower, demands, legs, pair, dt, starts, lengths, full, only, *, law=None, soft=None, bands=BANDS, group=40):
    """What a trial from rest shows of the full record: (length x start x action) for the whole building and for its poorest part of the height.

    ``full`` holds the largest value of every demand in the full record, ``only`` the demands to follow, in rising order.
    [REF docs/source/components/nonlinear_time_history/member_windows.py.md]
    """
    action, _, storey = (v[only] for v in labels(demands, legs))
    names, part, full = [a for a in ACTIONS if a in set(action)], _bands(storey, bands), np.asarray(full, float)[only]
    whole, parts = np.zeros((2, len(lengths), len(starts), len(names)))
    for low in range(0, len(starts), group):
        found = respond(tower, pair, dt, starts[low:low + group], int(round(lengths[-1] / dt)), law=law, soft=soft)
        use = np.concatenate(list(histories(demands, found, legs, only=only)), 2)
        cut = np.searchsorted(found.time, np.asarray(lengths) + 1e-6)
        best = np.maximum.accumulate([use[a:b].max(0) for a, b in zip([0, *cut[:-1]], cut)])
        at = slice(low, low + group)
        for k, name in enumerate(names):
            whole[:, at, k] = best[..., action == name].max(-1) / full[action == name].max()
            in_parts = [best[..., i].max(-1) / full[i].max() for i in ((action == name) & (part == b) for b in np.unique(part[action == name]))]
            parts[:, at, k] = np.min(in_parts, 0)
    return whole, parts


# --- the saved modes of one layout --------------------------------------------------------------------------------------------

def tower(found, *, stretch=1.0):
    """Modes with P-Delta and with the dampers, from the solver result. ``stretch`` makes all periods longer, for cracking and yielding.

    The modes hold only a few percent of the give at a damper. The rest comes from the unit pull of each leg.
    [REF docs/source/components/nonlinear_time_history/member_windows.py.md]
    """
    from components.linear_time_history.member_check import with_pdelta

    omega, unit = np.asarray(found["omega"], float), np.asarray(found["unit"], float)
    legs = found["leg_unit"].shape[1] if "leg_unit" in found else 0
    leg = np.asarray(found["leg_unit"], float) if legs else np.zeros((len(omega), 0))
    shape, soft = leg * (omega ** 2)[:, None], stretch ** 2
    basis = lambda values: with_pdelta(omega / stretch, found["factors"], values, found["phi"], weight_kN=found["weight_kN"],
                                       height_m=found["height_m"], turn_m2=found["turn_m2"])
    main = basis(unit)
    pull = np.asarray(found["pull"], float) + np.tensordot(shape.T, unit, 1) if legs else np.zeros((0, *unit.shape[1:]))
    return Tower(main.omega, main.factors, main.unit, np.asarray(found["residual"], float), main.phi, main.base, basis(leg * soft).unit if legs else leg,
                 np.asarray(found["leg_residual"], float) * soft if legs else np.zeros((2, 0)),
                 soft * (-np.asarray(found["leg_pull"], float) - leg.T @ shape) if legs else np.zeros((0, 0)), pull)


def save_modes(root, target, *, site=None, modes=48):
    """Solve one layout for its modes, member forces and damper legs, and keep them in one file. Nothing is written in the layout folder.

    ``site`` is another layout folder with the site values, for a layout whose own load combinations were not run yet.
    [REF docs/source/components/nonlinear_time_history/member_windows.py.md]
    """
    from components.linear_time_history.member_check import _site
    from components.model.damper_hosts import review_path
    from components.model.run_all_checks import study_wall_areas
    from components.nbc105.linear_foundation_combinations import modal_member_basis
    from components.ui.opensees_studio_case import load_case

    case = load_case(Path(root))
    values = _site(load_case(Path(site)) if site else case)
    areas = study_wall_areas(json.loads(Path(case.config_path).read_bytes()), None)
    if areas:
        values.update({f"aw_{axis.lower()}_m2": area for axis, area in areas.items()})
    hosts = review_path(case.root, case.model_sha256)
    rows = json.loads(hosts.read_bytes())["proposed"] if hosts.exists() else []
    legs = [(int(r["node_i"]), int(r["node_j"])) for r in rows]
    found = modal_member_basis(case.root, modes=modes, site=values, legs=legs)
    raw = json.loads((case.root / "OpenSees_Complete_Model_Data_V118.json").read_bytes())
    names = dict(place(found["frames"], raw), model_sha256=case.model_sha256, layout=case.root.name, legs=legs, storey=[int(r["storey"]) for r in rows],
                 walls=[{k: v for k, v in w.items() if isinstance(v, (str, int, float))} for w in found["walls"]])
    kept = {k: np.asarray(found[k]) for k in ("unit", "residual", "omega", "factors", "phi", "weight_kN", "height_m", "turn_m2", "corners_m",
                                              "leg_unit", "leg_residual", "leg_pull", "pull") if k in found}
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    np.savez(target, names=json.dumps(names), **kept)
    return Path(target)


def place(frames, raw):
    """Height of every frame piece and the side of the square columns, from the model data. [REF docs/source/components/nonlinear_time_history/member_windows.py.md]"""
    rows, areas = [], set()
    for frame in frames:
        source = raw["frames"][int(frame["tag"]) - 100001]
        if str(source["object"]) != str(frame["object"]):
            raise ValueError("The solver order of the frames changed. The storeys of the members cannot be read.")
        rows.append(dict(frame, z_m=max(raw["nodes"][str(node)][2] for node in source["nodes"])))
        if frame["category"] == "COLUMN":
            areas.add(round(source["properties"]["A"], 6))
    if len(areas) != 1:
        raise ValueError(f"One column size is needed, found areas {sorted(areas)}")
    return dict(frames=rows, column_m=round(areas.pop() ** .5, 4))


def read(path):
    """The saved solver result of one layout. [REF docs/source/components/nonlinear_time_history/member_windows.py.md]"""
    with np.load(path, allow_pickle=False) as data:
        found = {k: data[k] for k in data.files}
    return found | json.loads(str(found.pop("names")))


def layout_demands(found, model):
    """The demand rows of a saved layout on the modes ``model``. [REF docs/source/components/nonlinear_time_history/member_windows.py.md]"""
    return demand_rows(model, found["frames"], found["walls"], np.cumsum(found["height_m"]), found["corners_m"],
                       column_m=found["column_m"])


# --- all records ---------------------------------------------------------------------------------------------------------------

def read_pair(files):
    """Both components in m/s2 with the same length. [REF docs/source/components/nonlinear_time_history/member_windows.py.md]"""
    from components.inputs.records import _read_peer_text_record
    from components.nbc105.constants import GRAVITY_M_S2

    parts = [_read_peer_text_record(f)[:3] for f in files]
    if parts[0][1] != parts[1][1]:
        raise ValueError("Both components need the same time step")
    count = min(len(p[0]) for p in parts)
    return [np.asarray(p[0][:count], float) * (GRAVITY_M_S2 if str(p[2]) == "g" else 1.0) for p in parts], float(parts[0][1])


def end_of_shaking(pair, dt, *, part=.998, more_s=10.0):
    """Samples to follow: until ``part`` of the energy of both components has arrived, and ``more_s`` beyond. [REF docs/source/components/nonlinear_time_history/member_windows.py.md]"""
    energy = np.cumsum(sum(np.square(v) for v in pair))
    return min(len(energy) - 1, int(np.searchsorted(energy, part * energy[-1]) + more_s / dt))


def search_starts(pair, dt, *, most=MOST_STARTS):
    """Quiet samples about every half second over the strong shaking, at most ``most``: those with the most energy in the longest interval after them. [REF docs/source/components/nonlinear_time_history/member_windows.py.md]"""
    from components.nonlinear_time_history.window_study import quiet_starts

    kept = []
    for s in quiet_starts(pair, dt, most=1200):
        if not kept or (s - kept[-1]) * dt >= SEARCH_STEP_S - 1e-9:
            kept.append(int(s))
    kept = np.array(kept)
    energy = np.r_[0, np.cumsum(sum(np.square(v) for v in pair))]
    after = energy[np.minimum(kept + round(LENGTHS_S[-1] / dt), len(energy) - 1)] - energy[kept]
    return np.sort(kept[np.argsort(-after, kind="stable")[:most]])


def run_layout(path, records, case, target, *, events=None):
    """Every pair in both orders on one layout: full record, peak times and all trial intervals. Writes one file and returns its path.

    [REF docs/source/components/nonlinear_time_history/member_windows.py.md]
    """
    from components.model.common_sections import DAMPER

    found, (stretch, drift) = read(path), CASES[case]
    if not len(found["legs"]):
        found.pop("leg_unit", None)
    legs = [int(x) for x in found["storey"]] if len(found["legs"]) else []
    model = tower(found, stretch=stretch)
    soft, demands, law = softening(model, found, drift=drift), layout_demands(found, model), DAMPER if legs else None
    action, member, storey = labels(demands, legs)
    names = [a for a in ACTIONS if a in set(action)]
    out = dict(actions=np.array(names), action=action, member=member, storey=storey, model_sha256=np.array(found["model_sha256"]),
               periods_s=2 * np.pi / model.omega[:6], lengths_s=LENGTHS_S)
    for event, files in records.items():
        if events and event not in events:
            continue
        pair, dt = read_pair(files)
        starts = search_starts(pair, dt)
        out[f"{event}|starts_s"] = starts * dt
        for order, both in (("XY", pair), ("YX", pair[::-1])):
            keep_s = 2 * KEEP_S if len(pair[0]) * dt > LONG_S else KEEP_S
            full = respond(model, both, dt, [0], end_of_shaking(pair, dt), law=law, soft=soft, keep_s=keep_s)
            value, sample, line, low = [], [], {a: np.zeros(len(full.time), "f4") for a in names}, 0
            for part in histories(demands, full, legs):
                part = part[:, 0]
                at, here = part.argmax(0), action[low:low + part.shape[1]]
                sample.append(at), value.append(part[at, np.arange(len(at))])
                for a in set(here):
                    np.maximum(line[a], part[:, here == a].max(1), out=line[a])
                low += part.shape[1]
            value, sample = np.concatenate(value), np.concatenate(sample)
            whole, parts = shares(model, demands, legs, both, dt, starts, LENGTHS_S, value, leaders(value, action, storey), law=law, soft=soft)
            key = f"{event}|{order}|"
            out |= {key + "value": value.astype("f4"), key + "time_s": full.time[sample].astype("f4"), key + "line": np.stack([line[a] for a in names], 1)[::round(2 * KEEP_S / keep_s)],
                    key + "whole": whole.astype("f4"), key + "parts": parts.astype("f4")}
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    np.savez(target, **out)
    return target


def main(argv=None):
    """[REF docs/source/components/nonlinear_time_history/member_windows.py.md]"""
    from components.nonlinear_time_history import window_study

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    steps = parser.add_subparsers(dest="step", required=True)
    modes = steps.add_parser("modes", help="Solve every layout for its modes and member forces")
    modes.add_argument("folder", type=Path, help="Folder that holds M0 to M6")
    modes.add_argument("work", type=Path, help="Folder for the results of this study")
    modes.add_argument("--name", required=True, help="Short name of the building, without an underscore at the end")
    modes.add_argument("--site", type=Path, help="Layout folder with the site values, when these layouts have none yet")
    find = steps.add_parser("find", help="Run all pairs in both orders. Finished files are kept")
    find.add_argument("work", type=Path)
    find.add_argument("--records", type=Path, required=True, help="Layout folder with the linked ground motion pairs")
    find.add_argument("--case", action="append", choices=tuple(CASES), help="Stiffness case, repeat for more. Default: all three")
    find.add_argument("--workers", type=int, default=4, help="Layouts at the same time. One needs about 0.4 GB and 4 to 6 minutes")
    args = parser.parse_args(argv)
    if args.step == "modes":
        for root in sorted(p for p in args.folder.iterdir() if p.is_dir() and len(p.name) == 2 and p.name[0] == "M" and p.name[1].isdigit()):
            print("[OUTPUT]", save_modes(root, args.work / "modes" / f"{args.name}_{root.name}.npz", site=args.site), flush=True)
        return 0
    records = window_study._records(args.records)
    jobs = [(path, records, case, args.work / "runs" / f"{path.stem}_{case}.npz") for case in args.case or CASES for path in sorted((args.work / "modes").glob("*.npz"))]
    jobs = [j for j in jobs if not j[3].exists()]
    if args.workers < 1:
        done = [run_layout(*j) for j in jobs]
    else:
        with ProcessPoolExecutor(args.workers) as pool:
            done = list(pool.map(run_layout, *zip(*jobs))) if jobs else []
    for target in done:
        print("[OUTPUT]", target, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
