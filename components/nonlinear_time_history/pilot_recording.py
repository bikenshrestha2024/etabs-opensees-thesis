"""Accepted-state outputs for the full-domain damped-outrigger pilot.

[REF docs/source/components/nonlinear_time_history/pilot_recording.py.md]
"""
from __future__ import annotations

import csv
from itertools import groupby
import math

from components.nonlinear_time_history.component_response import select_native_components


GROUND_FILE = "Ground_Acceleration.csv"
STOREY_FILE = "Storey_Centre_History.csv"
BASE_CUT_FILE = "Physical_32_Common_Origin.csv"
MAXWELL_FILE = "Maxwell_Device_History.csv"
CONNECTION_FILE = "Damper_End_Actions.csv"
COVERAGE_FILE = "Pilot_Recorder_Coverage.json"
EDGE_FILE = "Edge_Drift.csv"
SYNC_FILE = "Kobe_History_Synchronization.json"

GROUND_FIELDS = ("time_s", "ag_X_m_s2", "ag_Y_m_s2")
BUILDING_FIELDS = ("time_s", "roof_X_m", "roof_Y_m", "max_drift_X", "max_drift_Y",
                   "base_Fx_kN", "base_Fy_kN", "base_Fz_kN")
DEVICE_RESPONSE_FIELDS = ("relative_displacement_m", "relative_velocity_m_s", "signed_force_kN")
STOREY_FIELDS = (
    "time_s", "storey", "master_tag", "master_X_m", "master_Y_m", "master_Z_m",
    "UX_m", "UY_m", "RZ_rad", "relative_vel_X_m_s", "relative_vel_Y_m_s",
    "relative_accel_X_m_s2", "relative_accel_Y_m_s2", "absolute_accel_X_m_s2",
    "absolute_accel_Y_m_s2", "drift_X", "drift_Y", "interstorey_RZ_rad",
)
MAXWELL_FIELDS = (
    "time_s", "element_tag", "native_force_kN", "terminal_displacement_m", "terminal_velocity_m_s",
    "piston_displacement_m", "implied_piston_velocity_m_s", "dashpot_power_kW", "dashpot_energy_kJ",
    "spring_energy_change_kJ", "terminal_work_kJ", "balance_residual_kJ",
)
REACTION_FIELDS = ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")
CONNECTION_FIELDS = ("time_s", "element_tag", "end", "node_tag", *REACTION_FIELDS)
BASE_CUT_FIELDS = ("time_s", "origin_X_m", "origin_Y_m", "origin_Z_m", *REACTION_FIELDS)
EDGE_FIELDS = ("time_s", "storey", "master_tag", "x_m", "y_m", "lower_tag", "upper_tag", "drift_X", "drift_Y")


def verify_kobe_histories(attempt, *, supports, devices, dt_s, prescribed_steps, accepted_samples):
    """Verify the committed Kobe clock and finite actions for the native tag inventories.

    [REF docs/source/components/nonlinear_time_history/pilot_recording.py.md]
    Adaptive substeps are permitted. Each prescribed time and the gravity
    baseline are required. The building, reaction and FVD clocks must agree.
    """
    support_tags, device_tags = set(supports), set(devices)
    if len(support_tags) != 32 or len(device_tags) != 40:
        raise ValueError("Kobe requires the exact inventories of 32 physical supports and 40 FVDs.")
    if not math.isfinite(dt_s) or dt_s <= 0 or prescribed_steps < 1:
        raise ValueError("Kobe requires a positive diagnostic or full-record time grid.")

    def reader(stream, required):
        rows = csv.DictReader(stream)
        if not set(required) <= set(rows.fieldnames or ()):
            raise ValueError(f"{stream.name} lacks required Kobe recorder fields.")
        return rows

    def finite(row, fields):
        try:
            values = tuple(float(row[field]) for field in fields)
        except (TypeError, ValueError) as error:
            raise ValueError("Kobe recorder values must be finite numbers.") from error
        if not all(map(math.isfinite, values)):
            raise ValueError("Kobe recorder values must be finite numbers.")
        return values

    def batches(stream, key, fields):
        rows = reader(stream, ("time_s", key, *fields))
        return groupby(rows, key=lambda row: finite(row, ("time_s",))[0])

    def check_group(groups, time_s, key, expected, fields):
        clock, rows = next(groups, (None, ()))
        if clock != time_s:
            raise ValueError(f"Kobe {key} history clock differs at {time_s:g} s.")
        tags = []
        for row in rows:
            tags.append(int(row[key] or ""))
            finite(row, fields)
        if len(tags) != len(expected) or set(tags) != expected:
            raise ValueError(f"Kobe {key} history changed its native tag inventory at {time_s:g} s.")

    sample_count, next_step = 0, 0
    prior = -math.inf
    tolerance = 1e-8
    endpoint = prescribed_steps * dt_s
    with ((attempt / "Building_History.csv").open(encoding="utf-8-sig", newline="") as building,
          (attempt / "Physical_32_Reactions.csv").open(encoding="utf-8-sig", newline="") as reactions,
          (attempt / "Native_Device_History.csv").open(encoding="utf-8-sig", newline="") as fvd_history):
        support_groups = batches(reactions, "support_tag", REACTION_FIELDS)
        device_groups = batches(fvd_history, "element_tag", DEVICE_RESPONSE_FIELDS)
        for row in reader(building, BUILDING_FIELDS):
            time_s = finite(row, BUILDING_FIELDS)[0]
            if not sample_count and time_s != 0.:
                raise ValueError("Kobe building history lacks its zero-time gravity baseline.")
            if time_s <= prior or time_s < 0. or time_s > endpoint + tolerance:
                raise ValueError(f"Invalid Kobe building history clock at {time_s:g} s.")
            target = next_step * dt_s
            if time_s > target + tolerance:
                raise ValueError(f"Kobe building history lacks the prescribed sample at {target:g} s.")
            if math.isclose(time_s, target, rel_tol=0., abs_tol=tolerance):
                next_step += 1
            check_group(support_groups, time_s, "support_tag", support_tags, REACTION_FIELDS)
            check_group(device_groups, time_s, "element_tag", device_tags, DEVICE_RESPONSE_FIELDS)
            sample_count += 1
            prior = time_s
        if next(support_groups, None) is not None or next(device_groups, None) is not None:
            raise ValueError("Kobe reaction or FVD history contains an extra sample.")
    if next_step != prescribed_steps + 1 or sample_count != accepted_samples:
        raise ValueError("Kobe history did not reach the prescribed endpoint with the receipt sample count.")
    return sample_count


def prepare_edge_sampler(ops, model):
    """Measure gravity-relative drift at aligned diaphragm perimeter nodes.

    [REF docs/source/components/nonlinear_time_history/pilot_recording.py.md]
    The first storey uses the fixed ground plane as its displacement reference.
    """
    groups = sorted(model["diaphragms"], key=lambda row: row["master_xyz"][2])
    below = {}
    below_z = model["base_z_m"]
    stations = []
    directions = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))
    for group in groups:
        above = {}
        for node in group["slave_node_tags"]:
            x, y, _ = model["nodes"][str(node)]
            xy = round(x, 6), round(y, 6)
            above.setdefault(xy, int(node))
        common = above.keys() & below.keys() if below else above.keys()
        z = group["master_xyz"][2]
        if not common or z <= below_z:
            raise ValueError(f"No usable perimeter stations at storey {group['storey_number']}.")
        boundary = {
            max(common, key=lambda xy: (ux * xy[0] + uy * xy[1], *xy)) for ux, uy in directions
        }
        for xy in sorted(boundary):
            low_node, high_node = below.get(xy), above[xy]
            low = ops.nodeDisp(low_node) if low_node is not None else (0., 0.)
            high = ops.nodeDisp(high_node)
            baseline = tuple(high[i] - low[i] for i in range(2))
            stations.append((group["storey_number"], group["master_tag"], z - below_z,
                             xy, low_node, high_node, baseline))
        below, below_z = above, z

    def sample(time):
        for storey, master, height, xy, low_node, high_node, baseline in stations:
            low = ops.nodeDisp(low_node) if low_node is not None else (0., 0.)
            high = ops.nodeDisp(high_node)
            drift = tuple((high[i] - low[i] - baseline[i]) / height for i in range(2))
            if not all(map(math.isfinite, drift)):
                raise ValueError(f"Nonfinite edge drift at storey {storey} and t={time:g} s.")
            yield dict(zip(EDGE_FIELDS, (time, storey, master, *xy, low_node, high_node, *drift), strict=True))

    return sample


def prepare_storey_sampler(ops, groups, *, base_z_m):
    """Sample gravity-relative floor center drift, twist, velocity and acceleration.

    [REF docs/source/components/nonlinear_time_history/pilot_recording.py.md]
    Each row records the actual diaphragm master. A center drift is distinct
    from a perimeter drift and the final accepted value is an endpoint value.
    """
    ordered = sorted(groups, key=lambda row: row["master_xyz"][2])
    if not ordered or len({row["storey_number"] for row in ordered}) != len(ordered):
        raise ValueError("Storey history requires one source diaphragm master per level.")
    positions = [base_z_m, *(row["master_xyz"][2] for row in ordered)]
    if any(not math.isfinite(z) for z in positions) or any(z <= prior for prior, z in zip(positions, positions[1:])):
        raise ValueError("Storey history needs increasing source master elevations above the base.")
    baselines = {int(row["master_tag"]): tuple(ops.nodeDisp(int(row["master_tag"]))) for row in ordered}

    def sample(time, ground):
        below = (0., 0., 0.)
        for i, row in enumerate(ordered):
            tag = int(row["master_tag"])
            source_xyz = row["master_xyz"]
            current = ops.nodeDisp(tag)
            initial = baselines[tag]
            motion = tuple(float(current[d] - initial[d]) for d in (0, 1, 5))
            velocity = ops.nodeVel(tag)[:2]
            acceleration = ops.nodeAccel(tag)[:2]
            absolute = tuple(x + ag for x, ag in zip(acceleration, ground, strict=True))
            height = positions[i+1] - positions[i]
            drift = ((motion[0] - below[0]) / height, (motion[1] - below[1]) / height)
            twist = motion[2] - below[2]
            row_values = (time, row["storey_number"], tag, *source_xyz, *motion, *velocity,
                          *acceleration, *absolute, *drift, twist)
            if not all(math.isfinite(x) for x in row_values):
                raise ValueError(f"Nonfinite floor response at diaphragm master {tag} and t={time} s.")
            below = motion
            yield dict(zip(STOREY_FIELDS, row_values, strict=True))

    return sample


def prepare_maxwell_sampler(params, baseline):
    """Accumulate a gap-free Maxwell diagnostic from accepted native link samples.

    [REF R05 Korkmaz & Kircil 2026, DOI 10.3390/buildings16040711, Eq. 5]
    The derived piston velocity is constitutive. Dissipated energy excludes
    spring storage. Terminal work uses signed force and axial displacement.
    """
    k, cd, alpha = (float(params[key]) for key in ("K", "Cd", "alpha"))
    if not (all(map(math.isfinite, (k, cd, alpha))) and k > 0 and cd > 0 and 0 < alpha <= 1):
        raise ValueError("Invalid gap-free Maxwell parameters.")
    gravity_force = baseline["signed_force_kN"]
    previous = None
    energy = work = 0.

    def sample(row):
        nonlocal previous, energy, work
        time, tag = row["time_s"], row["element_tag"]
        force = row["signed_force_kN"]
        u = row["relative_displacement_m"]
        rate = row["relative_velocity_m_s"]
        piston = u - (force - gravity_force) / k
        piston_rate = math.copysign((abs(force) / cd) ** (1. / alpha), force)
        power = force * piston_rate
        spring = (force ** 2 - gravity_force ** 2) / (2. * k)
        if previous is not None:
            t0, u0, f0, power0 = previous
            if time <= t0:
                raise ValueError(f"Maxwell samples for tag {tag} must have increasing times.")
            energy += .5 * (power + power0) * (time - t0)
            work += .5 * (force + f0) * (u - u0)
        values = (time, tag, force, u, rate, piston, piston_rate, power, energy, spring, work,
                  work - energy - spring)
        if not all(math.isfinite(value) for value in values):
            raise ValueError(f"Nonfinite Maxwell diagnostic for tag {tag} at t={time} s.")
        previous = (time, u, force, power)
        return dict(zip(MAXWELL_FIELDS, values, strict=True))

    return sample


def connection_end_actions(ops, device, time_s):
    """Return native twoNodeLink global resisting actions at both nodes.

    [REF OpenSees twoNodeLink element documentation]
    Actions are local connection demand inputs in the global coordinate system.
    No joint, anchorage, bolt or pin capacity is implied.
    """
    tag = device["tag"]
    vector = tuple(ops.eleForce(tag))
    if len(vector) != 12 or not all(math.isfinite(value) for value in vector):
        raise ValueError(f"Two-node link {tag} returned invalid global end actions at t={time_s} s.")
    for i, end in enumerate(("I", "J")):
        yield dict(zip(CONNECTION_FIELDS,
                       (time_s, tag, end, device["node_" + end.lower()], *vector[6 * i:6 * (i + 1)]),
                       strict=True))


def pilot_component_targets(ops, model, plan, explicit_roles, active_tags, element_map):
    """Select connected neighboring frames and walls and wall panels at the base.

    [REF docs/source/components/nonlinear_time_history/pilot_recording.py.md]
    Preserve source member roles and use the assembled element map for solver
    tags and native connectivity. This selection gives local histories.
    """
    attachments = {node for link in plan["links"] for node in link["nodes"]}
    targets = select_native_components(ops, model, explicit_roles, element_map, mode="all", device_tags=active_tags)
    base = float(model["base_z_m"])
    return [target for target in targets if attachments.intersection(target["nodes"]) or (
        target["source_namespace"] == "AREA" and any(
            math.isclose(ops.nodeCoord(node)[2], base, abs_tol=1e-8, rel_tol=0.) for node in target["nodes"])
    )]
