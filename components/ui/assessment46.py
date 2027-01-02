"""Per-interval NLTHA evidence. [REF docs/source/components/ui/assessment46.py.md]"""
from collections import Counter, defaultdict
from math import isfinite

# Map each published action exactly once. Additional evidence never replaces a project limit.
ACTIONS = {
    "Beam": {
        "beam_core": "Confined concrete strain proxy",
        "beam_shear_expected": "Shear and torsion together",
    },
    "Column": {
        "both_axes_use": "Concurrent P–M2–M3 interaction",
        "axial_use": "Separate axial check at 0.80 P0",
        "column_core": "Confined core strain proxy",
        "column_shear_expected": "Shear",
        "joint_shear": "Beam–column joint shear",
    },
    "Shear wall": {
        "wall_core": "Concrete index · boundary and web",
        "wall_aci_concrete": "Vertical concrete strain",
        "wall_aci_bars": "Sampled vertical bar strain",
        "wall_shear_pier": "Pier shear on plate alone",
        "wall_concrete_share": "Residual web shear and jamb links",
        "wall_shear_storey": "Storey shear",
        "wall_shear_strength": "Plane shear / nominal plate strength",
        "wall_shear_struts": "Diagonal concrete strain",
        "wall_shear_bars": "Horizontal bar strain",
        "wall_shear_angle": "Shear angle",
        "wall_bars": "Horizontal steel provision",
    },
    "Steel plate": {"plate_strain": "Peak vertical strain", "plate_shear": "Plate shear"},
    "Coupling beam": {"coupling_turn": "Hinge rotation at onset of strength loss"},
    "Steel brace": {"brace_shortening": "Post-buckling shortening", "brace_extension": "Post-yield extension"},
    "FVD": {"damper_force": "Force with margins", "damper_stroke": "Stroke with margins"},
    "Overall building": {"drift": "Peak edge drift"},
}

# These require evidence beyond a peak or a model parameter.
OPEN = {
    "Beam": {
        "Bar restraint": "Check cyclic compression, lateral support, hoop legs, hooks and laps at yielded bars.",
        "Receiver transfer": "Check joint reactions, direct pull and simultaneous unbalanced forces where present.",
    },
    "Column": {
        "Stability": "Verify second-order effects, slenderness and sustained gravity capacity after cycling.",
        "Bar restraint and joint development": "Verify restraint, splice locations and joint anchorage at peak cycles.",
    },
    "Shear wall": {
        "Composite interaction": "Verify compatible plate and RC forces, interface slip and the connection model.",
        "Force transfer": "Trace concurrent shear through jambs, collectors, splices and the foundation.",
    },
    "Steel plate": {
        "Cyclic strain": "Check reversal histories, local strain ranges and fatigue in addition to the vertical peak.",
        "Buckling": "Verify out-of-plane restraint, clear plate panels, imperfections and cyclic stability.",
        "Studs": "Verify interface shear, tension, spacing, welds and cyclic concrete breakout.",
        "Anchorage": "Trace plate forces across openings, transitions, splices and into the foundation.",
    },
    "Coupling beam": {
        "Degradation": "Check cyclic pinching, unloading and strength loss against representative tests.",
        "Anchorage": "Verify diagonal development, confinement and joint transfer. See Opening review for geometry.",
    },
    "Steel brace": {
        "Cyclic fracture": "Check local buckling, reversal history and fracture life against applicable cyclic tests.",
        "Connection capacity": "Check governing capacity-design forces, pin rotation, gussets, welds and receivers.",
    },
    "FVD": {
        "Qualification tests": "Obtain supplier tests covering force, travel, speed, cycle energy, temperature and supports.",
    },
    "Overall building": {
        "Residual drift": "Measure settled residuals after full motions. A short-window endpoint is insufficient.",
        "P–Δ": "Check geometric nonlinearity with concurrent gravity loading throughout both directions.",
        "Stability": "Verify gravity support, loss of stiffness and dynamic stability over complete histories.",
    },
}


def _unique(rows, field):
    result = {r[field]: r for r in rows}
    if len(result) != len(rows):
        raise ValueError(f"Duplicate assessment evidence for {field}")
    return result


def _finite(value):
    return isinstance(value, (float, int)) and isfinite(value)


def _peak(records, field):
    if not records or any(not _finite(r.get(field)) for r in records):
        raise ValueError(f"Incomplete saved values for {field}")
    return max(records, key=lambda r: r[field])


def rows(tables):
    """Join only on the published run identifier. [REF docs/source/components/ui/assessment46.py.md]"""
    groups = defaultdict(lambda: defaultdict(list))
    for name in ("Action checks", "Material states", "Drift and acceleration", "Wall and plate",
                 "Coupling actions", "Brace demands", "FVD demands"):
        for r in tables[name]:
            groups[r["Run"]][name].append(r)
    hardware = defaultdict(list)
    for r in tables["Braces and FVDs"]:
        for layout in r["Layouts"].split():
            hardware[layout, r["Family"]].append(r["Member"])
    result = []
    for run, decision in _unique(tables["Decision"], "Run").items():
        result.extend(_interval(decision, groups[run], hardware))
    return result


def _interval(d, data, hardware):
    prefix = {k: d[k] for k in ("Layout", "Interval", "Bars")}
    actions = _unique(data["Action checks"], "Key")
    materials = _unique(data["Material states"], "Family")
    if actions.keys() - {key for group in ACTIONS.values() for key in group}:
        raise ValueError("Unmapped project check in " + d["Run"])
    result = []

    def add(item, status, basis, value=None, unit=None, limit=None, dc=None, ratio=None, place=None, source=None):
        for number in (value, limit, dc, ratio):
            if number is not None and not _finite(number):
                raise ValueError(f"Invalid {item} in {d['Run']}")
        result.append({**prefix, "Member": member, "Consideration": item, "Status": status,
                       "D/C": dc, "Ratio": ratio, "Value": value, "Unit": unit, "Limit": limit,
                       "Location": place, "Basis or follow-up": basis, "Evidence": source,
                       "Schedule": d["Schedule"], "Run": d["Run"]})

    def reference(item, ratio, basis, source, place, value=None, unit=None, limit=None):
        add(item, "Above reference" if ratio > 1 else "Inside reference", basis,
            value, unit, limit, ratio=ratio, place=place, source=source)

    for member, keys in ACTIONS.items():
        if d["Decision"] == "Reviewed window · open":
            if ((member == "Steel brace" and not hardware[d["Layout"],"Steel brace"])
                    or (member == "FVD" and not hardware[d["Layout"],"Damper"])):
                add("Applicability", "Absent", "No such member in this layout.", source="Braces and FVDs")
            else:
                add("Recorded window", "Open", "Project checks in Later screens. See Building review for separate transfer and strain checks.",
                    source="Later screens")
            continue
        if d["Decision"] == "Awaiting saved review":
            add("Independent review pending", "Awaiting review", "See Later screens for available project ratios only.")
            continue
        if member in ("Steel brace", "FVD"):
            family, table, field = (("Steel brace", "Brace demands", "Brace") if member == "Steel brace"
                                    else ("Damper", "FVD demands", "Device"))
            devices = data[table]
            expected = hardware[d["Layout"], family]
            if not expected and not devices and not keys.keys() & actions.keys():
                add("Applicability", "Absent", "No such member in this layout.", source="Braces and FVDs")
                continue
            if not expected or Counter(expected) != Counter(r[field] for r in devices):
                raise ValueError(f"{family} IDs disagree with the schedule in {d['Run']}")
        for key, label in keys.items():
            if key not in actions:
                add(label, "Missing", "No matching project comparison.", source=key)
                continue
            a = actions[key]
            dc = a["D/C"]
            if not _finite(dc) or dc < 0:
                raise ValueError(f"Invalid project comparison for {key}")
            state = "Over limit" if dc > 1 else "Within screen"
            if a["Arithmetic"] == "Inspect" or (a["Division"] is not None and (a["Division"] > 1) != (dc > 1)):
                state = "Inspect"
            explanation = a["Action"] + ". " + a["Arithmetic"] + "."
            if key.endswith("_core"):
                if state == "Within screen":
                    state = "Verify mapping" if key == "wall_core" else "Proxy only"
                explanation = ("Check each web and end panel against its own strain cutoff. Interior tags may use an end limit."
                               if key == "wall_core" else
                               "Corner bar compression divided by section cutoff. Verify concrete at the core coordinates.")
            elif key == "axial_use":
                explanation = "Separate 0.80 P0 reference uses 36 MPa plain concrete and Fe550."
            elif key == "both_axes_use":
                explanation = "Simultaneous axial force and both moments, with confined core, plain cover and installed bars."
            elif member == "FVD":
                explanation = "Assumed model rating with project margins. Supplier qualification remains open."
            add(label, state, explanation,
                a["Demand"], a["Unit"], a["Limit"], dc=dc, place=f"{a['Location']} / S{a['Storey']}",
                source="Action checks / " + key)

        if member in ("Beam", "Column"):
            r = materials[member.upper()]
            reference("Unconfined cover strain", r["Cover D/C"],
                      f"{r['Cover crossings']} locations above cover limit. Review spalling and bar support.",
                      "Material states", r["Cover member"], r["Cover strain"], "strain", .006)
            add("Plastic rotation", "Demand only", ("Local y, larger end. Verify cyclic limit." if member == "Beam" else
                "Upper bound from both axes. End and time of each peak may differ. Verify cyclic limit."),
                1000 * r["Recorder rotation (rad)"], "mrad", place=r["Rotation location"], source="Material states")
        elif member in ("Shear wall", "Steel plate"):
            wall = member == "Shear wall"
            key = "RC" if wall else "Plate"
            w = data["Wall and plate"]
            if len(_unique(w, "Pier")) != 225:
                raise ValueError("Incomplete pier set in " + d["Run"])
            r = _peak(w, key + " ratio")
            reference("Net web shear" if wall else "N–M–V interaction", r[key + " ratio"],
                      "Separate net RC diagnostic. Keep simultaneous jamb forces." if wall else
                      "First-yield diagnostic. Verify concurrent forces, restraint and cyclic capacity.",
                      "Wall and plate", f"{r['Pier']} / S{r['Storey']} / {r[key + ' time (s)']:.6g} s",
                      r["RC (kN)"] if wall else None, "kN" if wall else None, r["RC limit (kN)"] if wall else None)
        elif member == "Coupling beam":
            beams = data["Coupling actions"]
            if len(_unique(beams, "Beam")) != 100:
                raise ValueError("Incomplete coupling beam set in " + d["Run"])
            r = _peak(beams, "Ratio")
            reference("Diagonal reinforcement and transfer", r["Ratio"],
                      "Sampled combined force sensitivity against Vn. Verify end equilibrium and detailing.",
                      "Coupling actions", f"{r['Opening']} / S{r['Storey']} / {r['Local time (s)']:.6g} s",
                      r["Demand (kN)"], "kN", r["Vn (kN)"])
        elif member == "Steel brace":
            def buckling_ratio(r):
                return max(0, r["Shortening (mm)"]) / r["Buckling (mm)"]
            r = max(devices, key=buckling_ratio)
            reference("Buckling onset", buckling_ratio(r), "Shortening relative to model onset. Review subsequent cycles.",
                      table, r[field], max(0, r["Shortening (mm)"]), "mm", r["Buckling (mm)"])
            for name in ("Tension", "Compression"):
                key = name + " (kN)"
                r = _peak(devices, key)
                add(name + " at connection", "Demand only", "Saved axial envelope. Capacity-design force may govern.",
                    max(0, r[key]), "kN", place=r[field], source=table)
        elif member == "FVD":
            for name, key, unit, note in (
                ("Terminal velocity", "Terminal speed (m/s)", "m/s", "Peak speed across the series assembly."),
                ("Dashpot velocity", "Inferred dashpot (m/s)", "m/s", "Inferred from force and the model law."),
                ("Dissipated energy", "Dashpot work (kJ)", "kJ", "Peak device work in this interval, excluding spring energy.")):
                r = _peak(devices, key)
                add(name, "Demand only", note, r[key], unit, place=r[field], source=table)
        else:
            r, = data["Drift and acceleration"]
            for axis in ("X", "Y", "Twist"):
                twist = axis == "Twist"
                unit = "mrad" if twist else "g"
                add("Torsion · floor twist" if twist else f"Absolute floor acceleration {axis}",
                    "Demand only", "Check floor rotation and simultaneous edge response." if twist else
                    "Compare floor demand with component-specific limits.",
                    r[f"{axis} ({unit})"], unit, place=f"S{r[axis+' storey']} / {r[axis+' time (s)']:.6g} s",
                    source="Drift and acceleration")
        for label, follow_up in OPEN[member].items():
            add(label, "Open", follow_up)
    return result


def overview(evidence):
    """Eight-group guide to the reviewed edition. [REF docs/source/components/ui/assessment46.py.md]"""
    for member, considerations, follow_up in (
        ("Beam", "Plastic rotation, concrete strain, shear, torsion and bar restraint",
         "Check cover loss, bar support and receiver restraint."),
        ("Column", "Concurrent P–M2–M3, confined core strain, shear and stability",
         "Check joints, bar support and second-order stability."),
        ("Shear wall", "Boundary strain, web shear, composite interaction and force transfer",
         "Verify interface forces, restraint and collectors."),
        ("Steel plate", "Cyclic strain, buckling, N–M–V, studs and anchorage",
         "Verify restraint, fatigue and load transfer."),
        ("Coupling beam", "Hinge rotation, degradation, diagonal steel and anchorage",
         "Verify cyclic response and development at the jambs."),
        ("Steel brace", "Buckling, shortening, cyclic fracture and connection capacity",
         "Qualify connections, gussets, receivers and fatigue life."),
        ("FVD", "Force, stroke, velocity, dissipated energy and qualification tests",
         "Confirm the supplier’s tested operating envelope."),
        ("Overall building", "Peak and residual drift, acceleration, torsion, P–Δ and stability",
         "Check full histories, settled drift and gravity support."),
    ):
        items = [r for r in evidence if r["Member"] == member and r["D/C"] is not None]
        peak = _peak(items, "D/C")
        yield {"Member": member, "Considerations": considerations, "Peak project D/C": peak["D/C"],
               "Action": peak["Consideration"], "Follow-up": follow_up,
               "Windows with project checks": len({r["Run"] for r in items}),
               "Peak layout": peak["Layout"], "Peak interval": peak["Interval"],
               "Peak schedule": peak["Schedule"], "Peak run": peak["Run"]}


def later(decision, checks):
    """Show later summaries separately. [REF docs/source/components/ui/assessment46.py.md]"""
    groups = {key: (family, name) for family, group in ACTIONS.items() for key, name in group.items()}
    for key, r in checks.items():
        family, label = groups.get(key, (r["member"], r["compared"]))
        value = float(r["use"])
        if not isfinite(value) or value < 0:
            raise ValueError("Invalid later comparison for " + key)
        yield {"Layout":decision["Layout"], "Interval":decision["Interval"], "Bars":decision["Bars"],
               "Member":family, "Consideration":label, "D/C":value, "Storey":r["storey"],
               "Location":r["place"], "Status":"Awaiting review", "Key":key, "Run":decision["Run"]}
