"""Accepted-state outputs for the full-domain damped-outrigger pilot.

[REF docs/source/components/nonlinear_time_history/pilot_recording.py.md]
"""
from __future__ import annotations

import math

from components.nonlinear_time_history.component_response import select_components


GROUND_FILE = "Ground_Acceleration.csv"
STOREY_FILE = "Storey_Centre_History.csv"
BASE_CUT_FILE = "Physical_32_Common_Origin.csv"
MAXWELL_FILE = "Maxwell_Device_History.csv"
CONNECTION_FILE = "Damper_End_Actions.csv"
COVERAGE_FILE = "Pilot_Recorder_Coverage.json"

GROUND_FIELDS = ("time_s", "ag_X_m_s2", "ag_Y_m_s2")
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


def pilot_component_targets(model, plan, explicit_roles, active_tags):
    """Select connected neighboring frames and walls and wall panels at the base.

    [REF docs/source/components/nonlinear_time_history/pilot_recording.py.md]
    Preserve source member roles. This adjacency-based selection gives local
    histories and does not establish a complete or equivalent section cut.
    """
    attachments = {node for link in plan["links"] for node in link["nodes"]}
    targets = select_components(model, explicit_roles, mode="all", device_tags=active_tags)
    base = float(model["base_z_m"])
    nodes = model["nodes"]
    return [
        target for target in targets
        if attachments.intersection(target["nodes"]) or (
            target["source_namespace"] == "AREA" and
            any(math.isclose(nodes[str(node)][2], base, abs_tol=1e-8) for node in target["nodes"])
        )
    ]
