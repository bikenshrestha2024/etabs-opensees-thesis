"""Align signed comparisons with the run list. [REF docs/source/components/ui/section58.py.md]"""
import math


def verified(data):
    """Return complete pairs only. [REF docs/source/components/ui/section58.py.md]"""
    responses = {r["run"]: r for r in data["Response"]}
    if len(responses) != len(data["Response"]):
        raise ValueError("Duplicate run in response table")
    pairs = {}
    for raw in data.get("Sections", ()):
        run, check = raw["run"], raw["check"]
        if run not in responses:
            # An independent publisher can be one table ahead during refresh.
            continue
        source = responses[run]
        if check not in ("wall_section", "coupling_signed") or check in pairs.setdefault(run, {}):
            raise ValueError("Unexpected or duplicate section check for " + run)
        if any(raw[k] != source[k] for k in ("layout", "event", "direction", "part")):
            raise ValueError("Section identity mismatch for " + run)
        row = dict(raw, storey=int(raw["storey"]))
        for field in ("use", "beside", "time_s", "N_kN", "V_kN", "M_kNm"):
            row[field] = float(raw[field])
            if not math.isfinite(row[field]):
                raise ValueError("Nonfinite section action for " + run)
        if not (1 <= row["storey"] <= 25 and row["place"].strip()
                and 0 <= row["time_s"] <= float(source["length_s"]) + .00005
                and min(row["use"], row["beside"]) >= 0):
            raise ValueError("Section time, member or range mismatch for " + run)
        if check == "coupling_signed" and row["use"] > row["beside"] + 1.e-5:
            raise ValueError("Signed coupling check above absolute envelope for " + run)
        pairs[run][check] = row
    return {run: group for run, group in pairs.items() if len(group) == 2}


def envelopes(data):
    """Read signed wall envelopes. [REF docs/source/components/ui/section58.py.md]"""
    from components.ui.wall58 import envelopes as read
    return read(data)


def wall_curve(wall, fcc, fy=550., plate_mpa=345.):
    """Trial 3 section resistance (N in kN, M in kN·m), compression positive.

    The cylinder strength comes from the one conversion of the project. Both steel
    moduli are in MPa. [REF docs/source/components/ui/section58.py.md]
    """
    import numpy as np
    from components.sections.concrete_grade import cylinder_strength

    length, plate, zone = wall["length_mm"], wall["plate_mm"], wall["end_zone_mm"]
    net, fc = wall["thickness_mm"] - plate, cylinder_strength(wall["fck_MPa"])
    hoop = 40. + 12.
    if not (all(map(math.isfinite, (length, net, plate, zone, fcc, fy, plate_mpa)))
            and net > 2 * hoop and 0 <= plate and hoop < zone < length / 2 and fcc >= fc > 0
            and fy > 0 and plate_mpa > 0):
        raise ValueError("Invalid Trial 3 wall geometry or material")
    step = length / 400
    x = (np.arange(400) + .5) * step
    end = (x < zone) | (x > length - zone)
    if not end.any() or end.all():
        raise ValueError("Trial 3 wall needs both end and web strips")
    count, size = wall["end_bars"] or (0, 0.)
    # The steel ratio of the ends also holds second bars beside the first ones.
    ends_area = 2 * (wall["end_ratio"] * wall["thickness_mm"] * zone if wall.get("end_ratio") else count * math.pi * size**2 / 4)
    web_area = wall["vertical_steel_mm2"] - ends_area
    bars = np.where(end, ends_area / end.sum(), web_area / (~end).sum())
    if not np.all((bars >= 0) & (bars < net * step)):
        raise ValueError("Invalid Trial 3 vertical reinforcement")
    fraction = (net - 2 * hoop) / net * (zone - hoop) / zone
    stress = .85 * np.where(end, fc + (fcc - fc) * fraction, fc)
    concrete = stress * (net * step - bars)
    beta = max(.65, .85 - .05 * (fc - 28) / 7)
    depth = length * np.r_[np.geomspace(.01, 1.2, 160), np.geomspace(1.25, 200, 60)][:, None]
    strain = .003 * (depth - x) / depth
    steel_stress = strain * 200_000.
    force = (np.where(x < beta * depth, concrete, 0.) + np.clip(steel_stress, -fy, fy) * bars
             + np.clip(steel_stress, -plate_mpa, plate_mpa) * (plate * step))
    steel = fy * bars.sum() + plate_mpa * plate * length
    n = np.r_[-steel, force.sum(axis=1), steel + concrete.sum()] / 1e3
    m = np.r_[0., (force * (length / 2 - x)).sum(axis=1), 0.] / 1e6
    return n, m
