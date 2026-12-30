"""Confined and unconfined strengths of the designed beams, columns, walls and coupling beams.

[REF NBC105-2025 Annex A §§4.1-4.3, 5.2-5.5, printed pp. 60–70, 76–80]
[REF L031 Mander et al. (1988) DOI 10.1061/(ASCE)0733-9445(1988)114:8(1804) for the hoop-confined concrete]
[REF docs/source/components/nbc105/member_strengths.py.md]

One concrete has several strengths, and each has its place. The cube strength names the grade. The design stress of IS 456:2000 §38.1(c)
decides the linear checks (gravity, static and response spectrum method). The cylinder strength is the plain concrete of the nonlinear
model, and the confined strength is the concrete inside the hoops of that model. The values come from the functions that build the
nonlinear sections, so the table and the model cannot differ.
"""
from __future__ import annotations

from collections import defaultdict

from components.nbc105.rc_section_design import CONCRETE_FACTOR
from components.nonlinear_time_history import designed_reinforcement as model

PLAIN_LIMIT = .0035          # largest strain of plain concrete in bending, IS 456:2000 §38.1(b)
BAR_LIMIT = .05              # largest tension strain of a main bar, ASCE/SEI 41-17 §10.3.3.1, p. 149
KINDS = (("beams", "Beams"), ("columns", "Columns"), ("walls", "Wall ends"), ("walls", "Wall webs"), ("coupling_beams", "Coupling beam diagonals"))


def _section(group, row, cover):
    """Section of a beam or column as the solver builds it. A row that names the place of every bar keeps these places.

    A row from a bar pack brings the finished section of the model as ``model_section``.
    [REF docs/source/components/nbc105/member_strengths.py.md]
    """
    if "model_section" in row:
        return row["model_section"]
    from components.nonlinear_time_history import depth650_sections as exact

    beam = group == "beams"
    saved = "inward_mm" in row if beam else "section_bar_centres_mm" in row
    build = (exact._beam if beam else exact._column) if saved else model.beam_section if beam else model.column_section
    return build(row, cover["BEAM" if beam else "COLUMN"])


def _squash(section, core, fco, fy):
    """Axial strength in kN with plain concrete, and of the confined core alone after the cover is lost."""
    _, width, depth, _, bars, cover, hoop, *_ = section
    steel, inside = sum(a for *_, a in bars), (width - 2 * cover - hoop) * (depth - 2 * cover - hoop)
    return (fco * (width * depth - steel) + fy * steel) / 1e3, (core["fcc"] * (inside - steel) + fy * steel) / 1e3


def _size(group, row):
    if group == "columns":
        return f"{row['size_mm']:.0f} × {row['size_mm']:.0f}"
    if group == "beams":
        return f"{row['width_mm']:.0f} × {row['depth_mm']:.0f}"
    return f"{row['thickness_mm']:.0f}" if group == "walls" else f"{1e3 * row['thickness_m']:.0f} × {1e3 * row['depth_m']:.0f}"


def _cage(row, fco, eps, fy, coefficient):
    """Concrete inside the hoops of one diagonal. Only the bars at the corners of a hoop count as held."""
    hoop, spacing, hoops = row["diagonal_hoops_mm"]
    return model.confined_concrete(*row["diagonal_cage_mm"], 0., hoop, spacing, row["diagonal_bars"][1], 2, 2 * int(hoops), fco, eps, fy, coefficient)


def concrete_rows(design):
    """Strengths and strains of the concrete of every member size. [REF docs/source/components/nbc105/member_strengths.py.md]"""
    from components.sections.column_confinement_option import resolve_ecu_coefficient

    fy, cover, coefficient, rows = float(design["steel_fy_MPa"]), design["cover_mm"], resolve_ecu_coefficient(), []
    for group, element in KINDS:
        same = defaultdict(list)
        for row in design[group]:
            grade = model.DesignedModel._grade(row["fck_MPa"])
            at = grade["fc_cylinder_mpa"], abs(grade["eps_c0"]), fy, coefficient
            if element == "Wall webs":
                core, hoops = None, None
            elif element == "Wall ends":
                if not row["end_bars"]:
                    continue
                core, hoops = model.wall_end_core(row, row["end_bars"][1], row["end_hoops"], *at), (row["end_hoops"]["hoop_mm"], row["end_hoops"]["spacing_mm"])
            elif group == "coupling_beams":
                if not row.get("diagonal_hoops_mm"):
                    continue
                core, hoops = _cage(row, *at), tuple(row["diagonal_hoops_mm"][:2])
            else:
                section = _section(group, row, cover)
                core = model.frame_core(section, *at, cross_tie_mm=row["hoops"].get("cross_tie_mm"))
                hoops = (row["hoops"]["hoop_mm"], row["hoops"]["spacing_mm"])
            same[_size(group, row), row["fck_MPa"]].append((core, hoops))
        for (size, fck), found in sorted(same.items()):
            grade, cores = model.DesignedModel._grade(fck), [c for c, _ in found if c]
            spread = lambda key, scale=1.: [scale * f(c[key] for c in cores) if cores else None for f in (min, max)]
            low, high = spread("fcc")
            peak, crushed = spread("ecc", 100.), spread("ecu", 100.)
            hoops = sorted({h for _, h in found if h})
            rows.append(dict(element=element, size=size, members=len(found), hoops=", ".join(f"{d:.0f}@{s:.0f}" for d, s in hoops) or "none", fck_MPa=fck,
                             design_MPa=CONCRETE_FACTOR * fck, cylinder_MPa=grade["fc_cylinder_mpa"], peak_pct=100 * abs(grade["eps_c0"]),
                             lost_pct=100 * abs(_cover_lost()), fcc_low_MPa=low, fcc_high_MPa=high, ecc_low_pct=peak[0], ecc_high_pct=peak[1],
                             ecu_low_pct=crushed[0], ecu_high_pct=crushed[1]))
    return rows


def _cover_lost():
    from components.nonlinear_time_history.material_source_sets import peer_single_source

    return peer_single_source()["frame_section"]["cover_epsU"]


def bend(section, fy, axial_kN, sign, confined):
    """Bend one section at constant axial force in OpenSees until its concrete reaches the strain limit.

    Returns the largest moment in kNm, the curvature at first yield, the last curvature (both per m) and what ended it. Yield is the first of a bar
    at its yield strain and 0.002 in the outer concrete. Plain concrete ends at 0.0035 in the outer fibre
    (IS 456:2000 §38.1(b)) and confined concrete at its own crushing strain at the edge of the core. In both, a bar may
    reach a tension strain of 0.05 (ASCE/SEI 41-17 §10.3.3.1, p. 149). ``sign`` is 1 for tension at the top. This clears the OpenSees model of the process.
    [REF docs/source/components/nbc105/member_strengths.py.md]
    """
    import openseespy.opensees as ops

    ops.wipe()
    try:
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        built = model.DesignedModel(ops, dict(steel_fy_MPa=fy))
        tag, half = built.section(*section, confined=confined), section[2] / 2e3
        limit, edge = (built.rows[0]["eps_cu"], half - (section[5] + section[6] / 2) / 1e3) if confined else (PLAIN_LIMIT, half)
        bar, first = max(sign * z for _, z, _ in section[4]) / 1e3, fy / built.card["frame_section"]["E0_mpa"]
        for node in (1, 2):
            ops.node(node, 0., 0., 0.)
        ops.fix(1, *[1] * 6)
        ops.fix(2, 0, 1, 1, 1, 0, 1)
        ops.element("zeroLengthSection", 1, 1, 2, tag)
        ops.timeSeries("Constant", 1)
        ops.pattern("Plain", 1, 1)
        ops.load(2, -axial_kN, 0., 0., 0., 0., 0.)
        for name, *values in (("constraints", "Plain"), ("numberer", "Plain"), ("system", "BandGeneral"), ("test", "NormUnbalance", 1e-3, 100), ("algorithm", "Newton"),
                              ("integrator", "LoadControl", 1.), ("analysis", "Static")):
            getattr(ops, name)(*values)
        if ops.analyze(1):
            raise RuntimeError("The section does not carry its axial force.")
        ops.loadConst("-time", 0.)
        ops.timeSeries("Linear", 2)
        ops.pattern("Plain", 2, 2)
        ops.load(2, 0., 0., 0., 0., float(sign), 0.)
        ops.integrator("DisplacementControl", 2, 5, sign * 1e-4 / half)
        ops.analysis("Static")
        moment, yielded, turn, ended = 0., None, 0., "no equilibrium"
        while turn < 1. / half:
            if ops.analyze(1):
                break
            middle, turn = ops.nodeDisp(2, 1), abs(ops.nodeDisp(2, 5))
            moment = max(moment, ops.getTime())
            if yielded is None and (middle + turn * bar >= first or turn * half - middle >= built.rows[0]["eps_c0"]):
                yielded = turn
            if turn * edge - middle >= limit or middle + turn * bar >= BAR_LIMIT:
                ended = "bar strain 0.05" if middle + turn * bar >= BAR_LIMIT else "core crushing" if confined else "concrete strain 0.0035"
                break
        return moment, yielded, turn, ended
    finally:
        ops.wipe()


def moment_rows(design):
    """Moment and ductility of the governing beam and column of every size, with plain and with confined concrete.

    A column size also gets the column with the largest compression, where hoops matter most.

    [REF docs/source/components/nbc105/member_strengths.py.md]
    """
    from components.sections.column_confinement_option import resolve_ecu_coefficient

    fy, cover, rows = float(design["steel_fy_MPa"]), design["cover_mm"], []
    for group, element, turns in (("beams", "Beams", (("Hogging", 1, "Mr_hogging_kNm"), ("Sagging", -1, "Mr_sagging_kNm"))),
                                  ("columns", "Columns", (("Either axis", 1, "Mr_kNm"),))):
        sizes = defaultdict(list)
        for row in design[group]:
            sizes[_size(group, row)].append(row)
        chosen = []
        for size, members in sorted(sizes.items()):
            worst = max(members, key=lambda r: r["use"])
            chosen.append((size, worst, "highest use"))
            pressed = max(members, key=lambda r: r.get("N_kN") or 0.)
            if (pressed.get("N_kN") or 0.) > (worst.get("N_kN") or 0.):
                chosen.append((size, pressed, "largest compression"))
        for size, row, reason in chosen:
            section, axial = _section(group, row, cover), row.get("N_kN") or 0.
            grade = model.DesignedModel._grade(row["fck_MPa"])
            fco = grade["fc_cylinder_mpa"]
            core = model.frame_core(section, fco, abs(grade["eps_c0"]), fy, resolve_ecu_coefficient(),
                                    cross_tie_mm=row["hoops"].get("cross_tie_mm"))
            squash = _squash(section, core, fco, fy)
            for direction, sign, key in turns:
                plain, held = (bend(section, fy, axial, sign, confined) for confined in (False, True))
                ductility = lambda found: found[2] / found[1] if found[1] else None
                rows.append(dict(element=element, size=size, member=str(row.get("beam") or row.get("column")), z_m=row["z_m"], reason=reason, direction=direction, axial_kN=axial,
                                 plain_axial_kN=squash[0], confined_axial_kN=squash[1],
                                 design_kNm=row[key], plain_kNm=plain[0], confined_kNm=held[0], plain_curvature=plain[2], confined_curvature=held[2],
                                 plain_ductility=ductility(plain), confined_ductility=ductility(held), ended_by=held[3]))
    return rows
