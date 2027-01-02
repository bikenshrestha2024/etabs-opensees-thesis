"""Trial 3 sampled force sensitivities, in kN and mm. [REF docs/source/components/ui/transfer_beams.py.md]"""
from collections import defaultdict
from math import cos, isclose, isfinite, radians, sin, tan

from components.nbc105 import rc_section_design as rc

# Trial 3 uses M45 and Fe550. Annex A Table 4.3 stops at Fe500.
# As in common_wall_bars.fit, this development estimate is an extrapolation.
_FY = 550.
_DEV = 1.5 * 36 * _FY / 500
_REACH = 1920.


def _integer(x):
    v = float(x)
    if not v.is_integer() or v <= 0:
        raise ValueError("Invalid coupling cage or level")
    return int(v)


def _geometry(level, n, db, angle, hoop, pitch, sets, across):
    # Two curtains and a continuous mid-plane plate in adjacent piers.
    plate, face = (55, 40 + 20 + 36) if level <= 5 else (36, 40 + 20 + 25)
    available = (600 - plate) / 2 - face - max(db, 25)
    a = radians(angle)
    p = db + max(db, 25)
    width = 2 * hoop + db + (across - 1) * p
    depth = 2 * hoop + db + (n // across - 1) * p
    horizontal = _DEV * db * cos(a)
    reach = horizontal + depth * sin(a) / 2
    cover = 750 - (1000 + (horizontal if level == 25 else 0)) * tan(a) - depth / (2 * cos(a))
    area = n * rc.bar_area(db)
    fits = reach <= _REACH and cover >= 40 and width <= available
    return dict(name=f"{n}Ø{db} ({across}×{n//across})", angle=angle, area=area, diameter=db,
                links=f"Ø{hoop} @ {pitch:g} mm × {sets}", width=width, depth=depth, clear=available,
                cover=cover, reach=reach, fits=fits, plate=plate, vn=2 * _FY * area * sin(a) / 1000)


def evaluate(rows):
    """Group verified sampled maxima by opening and installed cage. [REF docs/source/components/ui/transfer_beams.py.md]

    The Review 58 interaction adds simultaneous absolute actions. This is a sensitivity,
    separate from the NBC Annex A §5.5 shear equation and project hinge
    rotation check. Projection and along-bar development are reported
    separately for the installed diagonal at the recorded angle.
    """
    groups, seen = defaultdict(list), set()
    for r in rows:
        run, beam, opening = str(r["run"]), str(r["beam"]), str(r["opening"])
        if not run or not beam or not opening or (run, beam) in seen or (run, opening) in seen:
            raise ValueError("Missing or repeated coupling beam identity")
        seen.update(((run, beam), (run, opening)))
        level, n, db, hoop, sets = (_integer(r[k]) for k in ("storey", "bars", "diameter_mm", "hoop_mm", "sets"))
        angle, pitch = float(r["angle_deg"]), float(r["pitch_mm"])
        if level > 25 or n < 4 or n % 2 or db > 40 or not 0 < angle < 90 or not 0 < pitch <= 100:
            raise ValueError("Unexpected coupling beam detailing")
        v, m, axial, t = (float(r[k]) for k in ("V_kN", "M_kNm", "N_kN", "time_s"))
        if not all(map(isfinite, (v, m, axial, t))) or t < 0:
            raise ValueError("Invalid coupling beam sample")
        d = abs(v) + 2 * abs(m) / 2.0 + abs(axial) * tan(radians(angle))
        vn = 2 * _FY * n * rc.bar_area(db) * sin(radians(angle)) / 1000
        check = dict(demand_kN=d, nominal_kN=vn, design_kN=.87 * vn, ratio=d/vn, design_ratio=d/(.87 * vn))
        if not all(isfinite(value) and isclose(value, float(r[key]), rel_tol=1e-7, abs_tol=1e-7)
                   for key, value in check.items()):
            raise ValueError("Coupling sample disagrees with saved forces or installed cage")
        groups[level, beam, opening, n, db, angle, hoop, pitch, sets].append((d, run, t, v, m, axial))
    output = []
    for key, samples in sorted(groups.items()):
        level, beam, opening, n, db, angle, hoop, pitch, sets = key
        demand, run, t, v, m, axial = max(samples)
        base = _geometry(level, n, db, angle, hoop, pitch, sets, 2)
        use = demand / base["vn"]
        note = ("Outer projection exceeds 1920 mm" if base["reach"] > _REACH
                else "Verify cage width or cover" if not base["fits"]
                else "Along bar exceeds 1920 mm. Projection fits. Verify development." if _DEV * db > _REACH
                else "Projection fits. Verify development, confinement and joint transfer.")
        output.append({
            "Storey": level, "Beam": beam, "Run": run, "Ratio": use,
            "Finding": note, "Opening": opening, "Windows": len(samples), "Local time (s)": t,
            "V (kN)": v, "N (kN)": axial, "M (kN·m)": m, "Demand (kN)": demand,
            "Vn (kN)": base["vn"], "0.87Vn (kN)": .87 * base["vn"], "Reduced D/C": use / .87,
            "Installed": base["name"], "Angle (°)": angle, "Hoops": base["links"],
            "A (mm²)": base["area"], "Required A (mm²)": use * base["area"],
            "Reduced required A (mm²)": use * base["area"] / .87,
            "Extra A nominal (mm²)": max(0., use - 1) * base["area"],
            "Extra A reduced (mm²)": max(0., use / .87 - 1) * base["area"],
            "Plate (mm)": base["plate"], "Width (mm)": base["width"], "Available (mm)": base["clear"],
            "Cover (mm)": base["cover"], "Along bar (mm)": _DEV * db, "Outer reach (mm)": base["reach"],
            "Reach margin (mm)": _REACH - base["reach"],
            "Basis": "Sampled force sensitivity, separate from hinge rotation. Fe550 length extrapolated.",
            "Acceptance": "Open",
        })
    return output
