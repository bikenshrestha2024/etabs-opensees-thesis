"""Physical self-weight single-count audit, independent of support topology.

Native ETABS self-weight multipliers specify load-pattern allocation of
gamma*volume. OpenSees has no implicit self-weight for these elements:
assembled explicit nodal loads are the only gravity weight source.

[REF docs/source/components/model/single_count_self_weight.py.md]
"""
from __future__ import annotations
from collections import defaultdict
import math


def audit_self_weight_patterns(records, gravity_factors, mass_factors, *,
                               beam_weight_policy, joint_volume_policy):
    """Reject accidental double inclusion of the same geometric self-weight.

    [REF docs/source/components/model/single_count_self_weight.py.md]

    One physical member's full weight can be allocated to multiple patterns
    only if their combined factors for the analysed profile do not exceed 1.
    For the production configured gravity profile, we check its actual
    source pattern multipliers. The full 1D+1L runtime profile is checked
    independently using a physical sum of ETABS multipliers.
    """
    if not isinstance(records,list) or not records:
        raise ValueError("No native ETABS self-weight load-pattern multipliers")
    if not isinstance(gravity_factors,dict) or not isinstance(mass_factors,dict):
        raise ValueError("Missing gravity/mass pattern factors")
    seen=set();rows=[];physical=0.;configured=0.;mass=0.
    for i,rec in enumerate(records,1):
        pattern=str(rec.get("pattern","")).strip()
        if not pattern or pattern in seen:
            raise ValueError("Duplicate or empty ETABS self-weight pattern "+pattern)
        seen.add(pattern)
        # Zero-source-weight load patterns (including EQX, EQY) are
        # audited but do not require a gravity or seismic mass factor.
        # Nonzero source weight still demands two explicitly verified factors.
        try:
            m=float(rec["multiplier"])
        except (TypeError,ValueError,KeyError) as exc:
            raise ValueError("Invalid ETABS self-weight multiplier for "+pattern) from exc
        if not math.isfinite(m) or m<0:
            raise ValueError("Invalid/negative self-weight multiplier for "+pattern)
        zero_without_factors=(m==0 and
             (pattern not in gravity_factors or pattern not in mass_factors))
        if zero_without_factors:
            gf=mf=None
            applied_gravity=applied_mass=0.
        else:
            if pattern not in gravity_factors or pattern not in mass_factors:
                raise ValueError("Missing pattern factors for NONZERO self-weight "+pattern)
            try:
                gf=float(gravity_factors[pattern])
                mf=float(mass_factors[pattern])
            except (TypeError,ValueError,KeyError) as exc:
                raise ValueError("Invalid ETABS self-weight factors for "+pattern) from exc
            if not all(math.isfinite(v) and v>=0 for v in (gf,mf)):
                raise ValueError("Nonfinite/negative self-weight factor for "+pattern)
            applied_gravity=m*gf
            applied_mass=m*mf
        physical+=m
        configured+=applied_gravity
        mass+=applied_mass
        rows.append(dict(pattern=pattern,etabs_self_weight_multiplier=m,
                         configured_gravity_factor=gf,seismic_mass_factor=mf,
                         configured_weight_coefficient=applied_gravity,
                         mass_weight_coefficient=applied_mass,
                         factor_status=('ZERO_SELF_WEIGHT_NO_FACTORS_NEEDED' if zero_without_factors
                                        else 'EXPLICIT_FACTORS_VERIFIED')))
    eps=1e-8
    if physical>1+eps:
        raise ValueError(
            "DOUBLE COUNT RISK: ETABS source self-weight multipliers sum to "
            f"{physical:.8f} (>1), so the same model geometry is counted "
            "more than once in full 1D+1L. Correct original ETABS load patterns "
            "and re-export; never subtract support reactions to conceal it.")
    # A code-prescribed strength combination (e.g. 1.2D) legitimately
    # amplifies the load above physical weight. That is NOT geometric
    # double-counting and must never be treated as such.
    if mass>1+eps:
        raise ValueError("SEISMIC MASS REVIEW REQUIRED: mass from self-weight "
                         f"coefficient {mass:.8f} (>1) of physical weight.")
    if (beam_weight_policy=="ETABS_BEAM_CLEAR_LENGTH"
            and joint_volume_policy=="VERIFIED_SINGLE_OWNER"):
        raise ValueError("DOUBLE SUBTRACTION: beam clear length plus joint volume")
    return dict(schema="gravity-single-count-v1",
                status="SELF_WEIGHT_PATTERN_ACCOUNTING_PASS_NOT_JOINT_SOLID_VALIDATED",
                etabs_pattern_rows=rows,
                full_DL_LL_physical_self_weight_coefficient=physical,
                configured_gravity_self_weight_coefficient=configured,
                seismic_mass_self_weight_coefficient=mass,
                physical_weight_rule="gamma_kN_m3 * physical_member_volume_m3; load pattern multiplier allocates this single weight, not a second weight",
                beam_weight_policy=beam_weight_policy,
                joint_volume_policy=joint_volume_policy,
                geometric_joint_solid_ownership="NOT_ESTABLISHED_BY_THIS_AUDIT",
                independent_etabs_material_list="REQUIRED_FOR_FULL_WEIGHT_VALIDATION",
                warning=("Pattern allocation tests prevent adding the same full "
                         "member weight in two load patterns. They do not by "
                         "themselves detect intersections of beam, column, "
                         "slab and wall solids. Rigid offsets are stiffness "
                         "kinematics, not proof of a geometric mass deduction."))


def audit_slab_weight_delivery(data):
    """Reconcile gross slab self-weight through unfactored and applied joint FZ.

    [REF docs/source/components/model/single_count_self_weight.py.md]
    Use reconstructed horizontal polygon geometry in metres and gravity in kN.
    Check each source-slab contribution and the complete vertical load pattern
    at each joint, including any co-located frame weights or point loads.
    """
    allocation = data["single_count_self_weight_audit"]
    if allocation["joint_volume_policy"] != "AUDIT_ONLY":
        raise ValueError("Gross slab delivery requires the AUDIT_ONLY joint-volume policy.")
    active = {r["pattern"]: r for r in allocation["etabs_pattern_rows"]
              if r["etabs_self_weight_multiplier"] > 0}
    if not active:
        raise ValueError("No active source self-weight pattern.")
    nodes = data["nodes"]
    expected = defaultdict(float)
    target_moments = [0., 0.]
    area, count = 0., 0
    properties = set()
    for slab in data["shells"]:
        if slab["category"] != "FLOOR":
            continue
        tags = slab["nodes"]
        coords = [nodes[str(tag)] for tag in tags]
        if len(set(tags)) != 4 or max(z for _, _, z in coords) - min(z for _, _, z in coords) > 1e-7:
            raise ValueError("Slab self-weight audit expects a horizontal four-node cell.")
        edge_pairs = list(zip(coords, coords[1:] + coords[:1], strict=True))
        cross = [a[0]*b[1] - b[0]*a[1] for a,b in edge_pairs]
        area_twice = math.fsum(cross)
        cell_area = abs(area_twice)/2
        if cell_area <= 0:
            raise ValueError("Slab self-weight audit found a zero-area cell.")
        cx, cy = (
            math.fsum((a[i]+b[i])*c for (a,b),c in zip(edge_pairs, cross, strict=True))
            / (3*area_twice) for i in (0, 1)
        )
        if any(not math.isclose(center, math.fsum(p[i] for p in coords)/4, abs_tol=1e-7)
               for i,center in enumerate((cx, cy))):
            raise ValueError(f"Slab self-weight quarters do not preserve the centroid of {slab['object']}.")
        prop = slab["properties"]
        cell_weight = cell_area * prop["thickness"] * prop["weight"]
        if not math.isfinite(cell_weight) or cell_weight <= 0:
            raise ValueError("Slab self-weight inputs must give a positive finite cell weight.")
        count += 1
        area += cell_area
        properties.add((prop["property"], prop["thickness"], prop["weight"]))
        source = f"AREA:{slab['object']}"
        for pattern, allocation_row in active.items():
            allocated = cell_weight * allocation_row["etabs_self_weight_multiplier"]
            target_moments[0] -= cy*allocated
            target_moments[1] += cx*allocated
            for tag in tags:
                expected[pattern, source, str(tag)] += allocated/4
    if not count:
        raise ValueError("No floor shells in the selected model.")

    delivered = defaultdict(float)
    pattern_weight = defaultdict(float)
    for row in data["load_provenance"]:
        pattern, tag = row["pattern"], str(row["node"])
        if pattern not in active:
            continue
        down = row["downward_kN"]
        pattern_weight[pattern, tag] += down
        if row["component"] == "self_weight_floor":
            delivered[pattern, row["source"], tag] += down
    joints = []
    mx, my = 0., 0.
    for pattern, source, tag in sorted(expected.keys() | delivered.keys()):
        want, actual = expected[pattern, source, tag], delivered[pattern, source, tag]
        if not math.isclose(want, actual, rel_tol=1e-8, abs_tol=1e-8):
            raise ValueError(f"Slab self-weight differs at {source}, joint {tag}, pattern {pattern}.")
        x, y, z = nodes[tag]
        mx -= y*actual
        my += x*actual
        joints.append(dict(pattern=pattern, slab=source.removeprefix("AREA:"), node=tag,
                           x_m=x, y_m=y, z_m=z, expected_kN=want, delivered_kN=actual))
    if any(not math.isclose(v, w, rel_tol=1e-9, abs_tol=1e-6)
           for v,w in zip((mx, my),target_moments,strict=True)):
        raise ValueError("Slab self-weight nodal allocation does not preserve geometric moments.")

    max_pattern_error = 0.
    for pattern, row in active.items():
        unfactored, applied = (data[name][pattern] for name in ("unfactored_patterns", "gravity"))
        nodes_in_pattern = unfactored.keys() | applied.keys() | {
            tag for p,tag in pattern_weight if p == pattern
        }
        for tag in nodes_in_pattern:
            down = pattern_weight[pattern, tag]
            factor = row["configured_gravity_factor"]
            expected_fz = -down
            expected_applied = expected_fz * factor
            actual_fz = unfactored.get(tag, (0.,0.,0.))[2]
            actual_applied = applied.get(tag, (0.,0.,0.))[2]
            if not (math.isclose(expected_fz, actual_fz, rel_tol=1e-8, abs_tol=1e-8)
                    and math.isclose(expected_applied, actual_applied, rel_tol=1e-8, abs_tol=1e-8)):
                raise ValueError(f"Self-weight pattern FZ differs at joint {tag}, pattern {pattern}.")
            max_pattern_error = max(max_pattern_error, abs(expected_fz-actual_fz),
                                    abs(expected_applied-actual_applied))
    types = [dict(name=name, thickness_m=t, unit_weight_kN_m3=gamma)
             for name,t,gamma in sorted(properties)]
    return dict(status="SLAB_JOINT_WEIGHT_CONSERVED", slab_types=types, slab_cells=count,
                slab_count=len({j["slab"] for j in joints}), slab_area_m2=area,
                slab_weight_kN=math.fsum(delivered.values()), slab_weight_moments_kNm=[mx,my],
                full_self_weight_pattern_kN=math.fsum(pattern_weight.values()),
                maximum_joint_pattern_error_kN=max_pattern_error,
                geometric_joint_solid_ownership="NOT_ESTABLISHED"), joints
