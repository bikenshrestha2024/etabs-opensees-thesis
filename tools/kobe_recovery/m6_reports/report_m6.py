"""Build the M6 study note from the same validated snapshot used for Excel."""

import json, sys, subprocess
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.oxml import OxmlElement as elem
from docx.oxml.ns import qn

d = json.loads(Path("Results.json").read_bytes())
runs = d["runs"]
xy, yx = runs
doc = Document()
section = doc.sections[0]
section.page_width = Inches(8.5)
section.page_height = Inches(11)
section.left_margin = section.right_margin = section.top_margin = (
    section.bottom_margin
) = Inches(1)
for n, size in [
    ("Normal", 12),
    ("Title", 18),
    ("Heading 1", 15),
    ("Heading 2", 13),
    ("Footer", 10),
]:
    s = doc.styles[n]
    s.font.name = "Times New Roman"
    s.font.size = Pt(size)
    s.font.color.rgb = RGBColor(0, 0, 0)
    s.font.bold = n in ("Heading 1", "Heading 2", "Title")
    s.paragraph_format.space_before = Pt(10 if n.startswith("Heading") else 0)
    s.paragraph_format.space_after = Pt(6)
    s.paragraph_format.line_spacing = 1.1
    for el in s.element.xpath("./w:rPr/w:rFonts"):
        for key in list(el.attrib):
            if "theme" in key.lower():
                del el.attrib[key]
    for b in s.element.xpath("./w:pPr/w:pBdr"):
        b.getparent().remove(b)
foot = section.footer.paragraphs[0]
foot.alignment = 1
field = elem("w:fldSimple")
field.set(qn("w:instr"), "PAGE")
foot._p.append(field)
notes = []


def note(p, msg, link=None, url=None):
    marker = "[[S" + str(len(notes) + 1) + "]]"
    p.add_run(marker)
    notes.append((marker, msg, link, url))


def para(text):
    return doc.add_paragraph(text)


def h(txt, br=False):
    p = doc.add_heading(txt, 1)
    if br:
        p.paragraph_format.page_break_before = True
        p.paragraph_format.space_before = Pt(0)


def table(headers, rows, ws):
    t = doc.add_table(rows=0, cols=len(ws))
    t.autofit = False
    for c, w in zip(t.columns, ws):
        c.width = Inches(w)
    for i, values in enumerate([headers] + rows):
        row = t.add_row()
        if not i:
            row._tr.get_or_add_trPr().append(elem("w:tblHeader"))
        row._tr.get_or_add_trPr().append(elem("w:cantSplit"))
        for j, (cell, w, v) in enumerate(zip(row.cells, ws, values)):
            cell.width = Inches(w)
            a = cell.paragraphs[0]
            a.alignment = 2 if j else 0
            a.paragraph_format.space_before = Pt(3)
            a.paragraph_format.space_after = Pt(3)
            a.paragraph_format.keep_with_next = not i
            u = a.add_run(str(v))
            u.bold = not i
            u.font.size = Pt(10.5)
            if not i:
                sh = elem("w:shd")
                sh.set(qn("w:fill"), "E7EDF2")
                cell._tc.get_or_add_tcPr().append(sh)
    borders = elem("w:tblBorders")
    for k in ["top", "bottom", "left", "right", "insideH", "insideV"]:
        v = elem("w:" + k)
        for key, val in [("val", "single"), ("sz", "4"), ("color", "D9D9D9")]:
            v.set(qn("w:" + key), val)
        borders.append(v)
    t._tbl.tblPr.append(borders)


def intro(text):
    p = para(text)
    p.paragraph_format.space_before = Pt(6)
    return p


doc.add_heading("M6 damped outrigger response to the Kobe record", 0)
if any(r["stage"] == "FAILED" for r in runs):
    first = f"Analysis incomplete. XY reached {xy['accepted_s']:.6f} s and YX reached {yx['accepted_s']:.6f} s. Check the failed run log before interpreting the accepted response. Page 2 uses a separate sizing model."
elif d["complete"]:
    first = "Both orientations reached 40.94 s. The solver passed the three history and energy checks in each orientation. The results describe the model under one pair of recorded motions."
else:
    first = f"Interim results cover {xy['accepted_s']:.6f} s in XY and {yx['accepted_s']:.6f} s in YX of the 40.94 s record. Peak building demand and device adequacy remain open. The full-duration results on page 2 come from a separate sizing model."
note(
    para(d["attachment"] + ". " + first),
    "M6 study, Progress, Committed Iterations and Accepted Energy, XY and YX. The Excel Summary identifies the length of each accepted interval.",
)
h("Building and load path")
para(
    "The 25-storey model has a reinforced concrete core, moment frames and rigid floors. At storeys 13 and 25, eight X and twelve Y fluid viscous dampers replace diagonals at each level. X devices occupy bays B–C and F–G. All 36 belt members and 36 other cap diagonals remain steel."
)
para(
    "The proposed edge treatment adds two 600 × 800 mm beams per floor at X = 8 and 16 m between Y = 6 and 12 m. The 1 m slab grid has local refinement. The walls and slabs share 925 joints. The base transfers forces from 23 intermediate stations to 32 physical supports. Both nonlinear gravity checks found zero gap at the base."
)
table(
    ["Load state", "Applied (kN)", "Recovered (kN)", "Difference (kN)"],
    [
        [
            label,
            f"{v['applied_kN']:,.3f}",
            f"{v['reaction_kN']:,.3f}",
            f"{v['reaction_kN'] - v['applied_kN']:.2e}",
        ]
        for k, label in [
            ("Full", "Dead plus live"),
            ("Self", "Self-weight alone"),
            ("Edge", "Edge beams alone"),
            ("Seismic", "Seismic preload"),
        ]
        for v in [d["gravity"][k]]
    ],
    [2.05, 1.4, 1.5, 1.55],
)
note(
    intro(
        "The full check includes the new edge beams. The initial gravity state uses 275,618.695 kN dead and 30% of 48,000 kN live, including the occupied level at 95 m. Both runs equilibrated these loads in five increments before applying Kobe."
    ),
    "M6 edge-beam gravity audit, Verified and Support tables. Project mass basis follows NBC 105:2025, §5.2, table 5-1, p. 30.",
    "NBC 105:2025",
    "https://dudbc.gov.np/content/2399/2399-nbc-105-seismic-design-of-bu/",
)
h("Nonlinear components")
note(
    para(
        "Beam and column fibres use confined concrete cores. The beam trial uses 100 mm hoop spacing. Of 4,250 layered ShellMITC4 wall panels, 3,000 include confined boundary material. The 14,800 ShellDKGQ slab panels retain elastic bending at 25% of gross stiffness. One shear hinge replaces each of 100 opening headers. The remaining steel diagonals use axial Steel01 corotational trusses with 345 MPa yield stress and 1% hardening."
    ),
    "M6 native material and panel assignments. J. B. Mander, M. J. N. Priestley, and R. Park, “Theoretical Stress-Strain Model for Confined Concrete,” Journal of Structural Engineering 114 (1988), 1804–26, eqs. 22–29.",
    "Theoretical Stress-Strain Model for Confined Concrete",
    "https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)",
)
h("Selection of the 40 Maxwell dampers", True)
note(
    para(
        f"At storey 13 X, the original coefficient of 6,283 gave {d['baseline']['groups']['C']['screen_force_kN']:,.0f} kN against a 3,000 kN limit. Reducing it to 5,471 gave {d['selected']['groups']['C']['screen_force_kN']:,.0f} kN. The catalog omits the 20880 clevis-to-base length. Each diagonal uses one 20870 unit."
    ),
    "Taylor Devices, Fluid Viscous Damper Design Manual, project edition 3-24, table 7.1.1 and eq. 7.1.6. Taylor workbook, Catalog I13–J14 and Sizing C48–H51.",
    "Fluid Viscous Damper Design Manual",
    "https://www.taylordevices.com/damper-manual/",
)
note(
    para(
        "Taylor lists the 1,575 mm clevis-to-base 20870 at 975 kg. The 40 bare units weigh 382.590 kN. The model retains the 457.414 kN diagonal allowance pending installed weights for the entire assembly. Replace this allowance once, including the extenders and connections."
    ),
    "Taylor Devices, metric dimensions, revision 2-2025, p. 1, model 20870. Verify the scope of pins with the supplier.",
    "Damper dimensions and mass",
    "https://www.taylordevices.com/custom/pdf/brochures/Taylor%20Devices%20FVD%20Dimensions_Metric.pdf#page=1",
)
note(
    para(
        "Each damper has a spring and nonlinear dashpot in series. The trial uses a combined spring stiffness of 362,478 kN/m, including the HSS extender, and a velocity exponent of 0.40. The nominal coefficient is 5,471 kN/(m/s)⁰·⁴. The force screen takes the larger of peak simulated force and 115% of the nominal coefficient times peak piston speed raised to 0.40. Travel includes a 10 mm allowance."
    ),
    "OpenSeesPy, “ViscousDamper Material,” §4.14.5.4, spring and dashpot definition. The parameter choices and allowance come from the M6 study.",
    "ViscousDamper Material",
    "https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html",
)
groups = d["selected"]["groups"]
names_by_group = dict(zip("CDEF", ["13 X", "13 Y", "25 X", "25 Y"]))
force_key = max(groups, key=lambda k: groups[k]["screen_force_kN"])
stroke_key = max(groups, key=lambda k: groups[k]["screen_travel_mm"])
alternative = max(
    g["screen_force_kN"]
    for c in d["sensitivity"]["cases"]
    for g in c["groups"].values()
)
mass_pct = d["selected"]["modal_mass_pct"]
table(
    ["Storey / axis", "Units", "Original kN", "Revised kN", "Force use", "Travel mm"],
    [
        [
            name,
            g["count"],
            f"{d['baseline']['groups'][k]['screen_force_kN']:,.1f}",
            f"{g['screen_force_kN']:,.1f}",
            f"{g['screen_force_kN'] / g['force_limit_kN']:.1%}",
            f"{g['screen_travel_mm']:.1f}",
        ]
        for k, name in zip("CDEF", ["13 X", "13 Y", "25 X", "25 Y"])
        for g in [groups[k]]
    ],
    [1.1, 0.61, 1.22, 1.18, 1.05, 1.34],
)
intro(
    f"Storey {names_by_group[force_key]} governs at {groups[force_key]['screen_force_kN']:,.1f} kN. The largest simulated force was {max(g['peak_force_kN'] for g in groups.values()):,.1f} kN. Storey {names_by_group[stroke_key]} governs travel. Building piston movement subtracts F/K from link movement at each step."
)
h("Sensitivity to time step and orientation")
note(
    para(
        f"After host removal, the gravity-loaded sizing model crosses 90% at X mode 9 and Y mode 13. Its 96-mode reference checks device response. The nonlinear building analysis uses direct integration. It captures {mass_pct[0]:.2f}% of X mass and {mass_pct[1]:.2f}% of Y mass. Nonlinear dampers act on that linear modal basis. Both schedules ran for 40.94 s in XY and YX at 85%, 100% and 115% of nominal damping. Halving the internal step from 2.5 to 1.25 ms changed the largest individual peak-force comparison by less than 0.006%."
    ),
    "M6 modal basis, Plan, Baseline and Selected link trials. For the influence of building stiffness and outrigger location, see “Optimal parameters for tall buildings with a single viscously damped outrigger considering earthquake and wind loads.” The M6 dimensions and coefficients are project inputs.",
    "Optimal parameters for tall buildings with a single viscously damped outrigger considering earthquake and wind loads",
    "https://doi.org/10.1002/tal.2003",
)
para(
    f"The trial uses the 7,102 mm chord for flexible length. The 1,575 mm body leaves at most 5,527 mm for the extender and fittings. Four other stiffness cases peaked at {alternative:,.1f} kN. Confirm actual length and joint flexibility. See Excel Sizing."
)
h("Nonlinear response and numerical checks", True)
note(
    para(
        "OpenSeesPy applies the two registered components in both orders at 0.01 s intervals. Each component contains 4,095 samples. Acceleration in g is multiplied by 9.81 with no further scaling. The matched-file scaling logs remain unverified. The two orientations use the same earthquake."
    ),
    "M6 native motion records, Ground Acceleration and Progress. The supplied pair targets Soil C. See PEER, Guidelines for Performance-Based Seismic Design of Tall Buildings, version 2.03, 2017, for the broader assessment framework.",
    "Guidelines for Performance-Based Seismic Design of Tall Buildings",
    "https://peer.berkeley.edu/publications/2017-06",
)
note(
    para(
        "The gravity-loaded period is 2.143 s. Rayleigh damping targets 2.5% at 3.214 and 0.536 s and excludes the devices from the structural region. Newton iterations use a displacement-increment norm of 10⁻⁸ with a 48-iteration limit. After rejection, the workflow checks rollback, tries line search and subdivides the interval as needed."
    ),
    "OpenSeesPy, “Newton with Line Search.” The step limits, 5% energy check and convergence tolerance are project settings.",
    "Newton with Line Search",
    "https://openseespydoc.readthedocs.io/en/stable/src/newtonLineSearch.html",
)


def gauge(r, suffix):
    return max(abs(v[0]) for k, v in r["gauges"].items() if suffix in k)


lines = [
    ("Accepted time (s)", lambda r: f"{r['accepted_s']:.6f}"),
    (
        "Accepted increments / rejected attempts",
        lambda r: f"{r['steps']} / {r['retries']}",
    ),
    (
        "Peak roof X / Y (mm)",
        lambda r: (
            f"{r['peaks']['roof_X_m'] * 1000:.2f} / {r['peaks']['roof_Y_m'] * 1000:.2f}"
        ),
    ),
    (
        "Maximum drift X / Y",
        lambda r: f"{r['peaks']['max_drift_X']:.4%} / {r['peaks']['max_drift_Y']:.4%}",
    ),
    ("Peak FVD force (kN)", lambda r: f"{r['max_force']:,.2f}"),
    ("Peak piston movement (mm)", lambda r: f"{r['max_piston_mm']:,.3f}"),
    (
        "Wall 405, peak absolute vertical strain",
        lambda r: f"{gauge(r, 'WALL_405_STRAIN_GAUGE'):.3e}",
    ),
    ("Hinge 474, peak absolute shear (kN)", lambda r: f"{gauge(r, 'shear_kN'):,.2f}"),
    ("Peak force residual norm (kN)", lambda r: f"{gauge(r, 'l2_force_kN'):.3e}"),
    ("Device work (kJ)", lambda r: f"{r['device_work']:,.4f}"),
    ("Peak energy error / peak input work", lambda r: f"{r['closure']:.4%}"),
]
table(
    ["Measure", "XY", "YX"],
    [[label, fn(xy), fn(yx)] for label, fn in lines],
    [3.3, 1.6, 1.6],
)
limit_msg = (
    "At least one device exceeds the project limits. Review the schedule."
    if any(max(r["force_ratio"], r["travel_ratio"]) > 1 for r in runs)
    else "Device demands remain within the project limits over the intervals shown."
)
intro(
    limit_msg
    + " Piston movement excludes the 10 mm allowance. Wall strain is a gauge average. At 3.31, 5 and 40.94 s, the solver checks recorder coverage and a 5% limit on peak absolute energy imbalance divided by peak absolute input work."
)
h("Limits on interpretation")
para(
    "Connection strength, prototype testing, installed weight, wall ultimate strain, brace buckling and reinforcement detailing still require independent checks. This single pair cannot establish code performance or qualify hardware for construction."
)
if "joints" in d:
    j = d["joints"]
    h("Load transfer at the core openings", True)
    intro(
        f"The original model used four extra attachments per header. The revision uses shared slab joints. Both retain 100 shear springs, 32 supports and 40 dampers. Page 3 uses {d['attachment'].lower()}."
    )
    h("Guided displacement at opening 474")
    names = {
        "bare": "Beam only",
        "distributed": "Four attachments",
        "shared": "Shared joints",
        "links_only": "Links without panels",
        "flexible": "Released in-plane test",
    }
    table(
        ["Local test", "Reaction (kN)", "Hinge (kN)", "Other (kN)"],
        [
            [names[k], f"{r:,.1f}", f"{v:,.1f}", f"{u:,.1f}"]
            for k, mm, r, v, u in j["openings"]
            if mm == 5
        ],
        [2.4, 1.5, 1.3, 1.3],
    )
    note(
        para(
            "A 5 mm imposed jamb displacement produces a large additional transfer through the links even with the slab panels removed. The shared-joint case reduces this bypass. These forces apply to the clamped test only."
        ),
        "M6 Load_Path, Opening_474.csv. Both displacement signs were checked with independent reactions at the right cut.",
    )
    h("Full-building checks on the alternative")
    mass = j["modal"]["modal_mass_ratio"]
    para(
        f"All five gravity cases balance. The revised 96-mode steel reference captures {mass['X']:.2%} in X and {mass['Y']:.2%} in Y. All 100 isolated shear springs reached their target plateaus during reversals. These checks exclude post-peak response."
    )
    h("Wall equilibrium and uncertainty")
    v = next(r for r in j["piers"] if r[:4] == ["YX", 4, "W", "residual"])
    note(
        para(
            f"The west storey 4 wall cut showed a {v[7]:.2f} kN free-joint imbalance after the force test passed. Halving the step did not consistently resolve it. The cut uses an approximate axial load and imposed floor motions. It cannot establish the cause of a whole-building rejection."
        ),
        "The OpenSees FSAM source updates cracking state during commitment. Compare the recorded test norm with the force after that update.",
        "OpenSees FSAM source",
        "https://github.com/OpenSees/OpenSees/blob/master/SRC/material/nD/FSAM.cpp",
    )
    test_rows = [
        row
        for row in j.get("corner", [])
        if row[0] == "force" and row[1] == 1 and row[5] is not None
    ]
    if test_rows:
        row = test_rows[0]
        para(
            f"In the east roof cut at 2.59 s the force test reached {row[4]:.2g}. After commitment the Y imbalance at node 4080 was {row[5]:.2f} kN. See Excel Joints for the step comparison."
        )
    if j.get("cm"):
        para(
            f"One discarded trial changed the isolated ConcreteCM stress by {j['cm']['difference_kN_m2']:.2f} kN/m². A different wall law reduced the local imbalance but changed peak forces. Its cyclic response needs calibration."
        )
    lead = j["traces"][0]["last"]
    if lead:
        para(
            f"Original XY last rejection at {lead['start_s']:.7f} s. The largest correction was at node {lead['node']} in {lead['dof']}. This locates a joint for review. It does not prove component failure."
        )
    if "law" in j:
        law = j["law"]
        v = law["jump"]
        h("Local force change at the east core", True)
        intro(
            "At 2.59 s a second crack formed at integration point 4 in the central concrete layer of panel 106138. The wall response changed as OpenSees committed the step. This finding applies to the isolated roof test."
        )
        note(
            para(
                f"The replay used all four recorded strain paths and reproduced 1,212 stress states. With the strain held fixed, shear stress changed by {v['gp4_delta_tau_kPa']:,.1f} kPa at point 4. Integrating the change through the 0.3573 m core gives the following joint forces."
            ),
            "M6, Load_Path/Law/Cyclic/Replay.json and Stress.csv. See the OpenSees FSAM implementation for the crack update.",
            "OpenSees FSAM implementation",
            "https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/FSAM.cpp#L887-L1108",
        )
        table(
            ["Node and axis", "Predicted (kN)", "Recorded (kN)", "Source"],
            [
                [
                    "4080 Y",
                    f"{v['predicted_4080_y_kN']:+.5f}",
                    f"{v['observed_4080_y_kN']:+.5f}",
                    "Same test",
                ],
                [
                    "4074 Z",
                    f"{v['predicted_4074_z_kN']:+.5f}",
                    f"{v['previous_slab_4074_z_kN']:+.5f}",
                    "Earlier trace",
                ],
            ],
            [1.6, 1.65, 1.65, 1.6],
        )
        para(
            f"The new test recorded a peak absolute imbalance of {v['observed_max_abs_kN']:.5f} kN at this step. The full building did not record these layer stresses at the original XY stop. The precise failure mechanism there remains open."
        )
        h("What the material tests change")
        w = law["curves"][0]
        note(
            para(
                f"The original web and cover concrete reached {w[3]:.3f} MPa in free compression against a {w[1]:.3f} MPa target. A separate fit recovered {w[5]:.3f} MPa. The tensile stress still peaked about 22% early in strain. The original boundary uses FSAM. A second fit tests a different matrix at seven confinement levels."
            ),
            "Load_Path/Law, Web.json, WebFit.json, Trial.json and Calibrated.json. The OpenSees plastic damage concrete parameters require a separate check.",
            "OpenSees plastic damage concrete",
            "https://opensees.github.io/OpenSeesDocumentation/user/manual/material/ndMaterials/PlasticDamageConcretePlaneStress.html",
        )
        para(
            f"The fitted law removed the local jump. Mean work over the two shear loops fell from {law['loop'][0]:.4f} to {law['loop'][1]:.4f} kJ/m³ ({law['change']:+.2%}). Halving the step changed the checked peak actions and edge strain by up to {law['step_change']:.3%} in the fitted cuts."
        )
        if "wall405" in j:
            first, second = j["wall405"][1:]
            para(
                f"In the revised XY building, panel 118473 of wall 405 developed a second crack at points 4 and 3. At 2.28 and 2.32 s the predicted force changes of {first[2]:.3f} and {second[2]:.3f} kN matched the opposing vertical residuals at nodes 18660 and 18663. See the workbook’s Crack check sheet."
            )
        h("Use of the results")
        para(
            "PeakPair tests sensitivity to a different wall law. It retains the common slab joints, 32 supports, 40 dampers and separate reinforcing layers. Agreement in monotonic compression leaves cyclic behaviour unverified. Keep its results separate from the FSAM histories."
        )
    if "controls" in j:
        checks = j["controls"]
        h("How movement crosses the slab edge", True)
        intro(
            "The largest corrections at 2.20 and 2.42 s in the revised XY run involved rotation beside the coupling beams. Each monitored joint belongs to three slab panels. We checked how much those panels rotate when the header moves."
        )
        para(
            "At node 24706, the test imposed a 1 mm upward movement at the adjacent header seat. The corners trial allowed the other edge midpoints to move. The perimeter trial prescribed compatible edge movement. The same control points drove a four-panel alternative."
        )
        table(
            ["Patch", "Control", "Rotation (mrad)", "Force (kN)"],
            [[r[0], r[1], f"{r[3]:.4f}", f"{r[4]:.3f}"] for r in checks["unit"]],
            [1.4, 1.6, 2, 1.5],
        )
        para(
            "The regular patch rotated less. Both meshes balanced the imposed load, and both were consistent with the limited recorded corrections. Changing one patch in isolation would leave unmatched nodes at its edges. The building mesh remains unchanged."
        )
        h("Two recovery methods checked")
        ref, trial = checks["acceleration"]
        para(
            f"Correcting six accelerations at 2.59 s in the roof cut reduced the target imbalance to {trial[1]:.2g} kN. Another equation retained {trial[2]:.2f} kN. Over the next seven increments, peak Y acceleration at 4080 increased from {ref[3]:.3f} to {trial[3]:.3f} m/s² and reversed repeatedly. The peak remaining force was about 128 kN with either method. This adjustment was rejected."
        )
        note(
            para(
                "The storey 15 YX cut stopped before 2 s with both Newmark and TRBDF2 at both resolutions. The storey 3 cut reached 2.90 s with both methods, with substantial force residuals. A successful time step does not establish equilibrium after a state change."
            ),
            "Load_Path/Slab, Law/Jump, Jambs and OpenSeesPy TRBDF2. See Excel Recovery for force signs, retry counts and time limits.",
            "OpenSeesPy TRBDF2",
            "https://openseespydoc.readthedocs.io/en/latest/src/trbdf2.html",
        )
        if "matrix" in checks:
            para(
                "Changing only the confined boundary matrix took the storey 15 cut to 2.90 s without retries at both resolutions. Changing only the web and covers stopped at 1.92 and 1.725625 s. This isolates material sensitivity in this cut. The Wall controls sheet gives the matched comparisons."
            )
        h("Limits on interpretation")
        para(
            "These tests isolate mechanisms at the openings. Full XY and YX interpretation requires complete records, checks on the final damper demands, force and energy balance, and review of the model assumptions."
        )
        if "beam829" in checks:
            beam = checks["beam829"]
            event = beam["event"]
            triangle, smooth = beam["summary"]
            h("Beam 829 at a reversal", True)
            intro(
                f"At storey 19 in bay W42, the revised XY run rejected a Newton step from {event['committed_s']:.2f} to {event['attempted_s']:.2f} s. The vertical correction across spring {event['element']} was {1000 * event['correction_j_minus_i_m']:+.4f} mm, or {event['correction_over_sy']:+.2f} times its first backbone slip. Rotation at slab node {event['adjacent_node']} ranked first in the recorded corrections. These iterations cannot establish physical slip or yielding."
            )
            para(
                "The local test retains both beam halves, six rigid arms and the shear spring. The right end moves from 0 to +5, −5, +5 and 0 mm. A second path smooths each leg with a half cosine. Each method faces 14 tests per path, including static and transient runs with and without eight slab panels."
            )
            table(
                ["Completed tests", "Newton", "Line search", "Initial then current"],
                [[r[0], *r[1:4]] for r in beam["summary"]],
                [1.8, 1.1, 1.45, 2.15],
            )
            note(
                intro(
                    f"Newton used initial stiffness first and current stiffness thereafter in the last column. All cases reached the {triangle[4]:,.2f} kN shear plateau. The largest free force residual at an accepted step was {max(triangle[6], smooth[6]):.2g} kN. Repeating the triangular test produced an identical history."
                ),
                "M6, Load_Path/Reversals/Rejected_XY.csv and Reversal829_1, Reversal829_2 and Reversal829_smooth. See Excel Beam 829 for peak slip and balance. OpenSeesPy Newton algorithm.",
                "OpenSeesPy Newton algorithm",
                "https://openseespydoc.readthedocs.io/en/latest/src/newton.html",
            )
            h("Sensitivity to the transient step")
            para(
                "With the slab and initial-then-current Newton, each leg lasts 0.4 s. Work integrates signed spring shear against slip over the four legs."
            )
            work = {(r[0], r[2]): r[7] for r in beam["slab"] if r[1]}
            table(
                ["Step (ms)", "Steps per leg", "Triangle (kJ)", "Smooth (kJ)"],
                [
                    [
                        f"{400 / n:.2f}",
                        n,
                        f"{work['Triangle', n]:.4f}",
                        f"{work['Smooth', n]:.4f}",
                    ]
                    for n in (40, 80, 160, 320)
                ],
                [1.4, 1.55, 1.8, 1.75],
            )
            intro(
                "Triangular work falls and rises again as the step shrinks. Completion alone leaves step convergence open. Prescribed end motion excludes the walls and Kobe excitation. This test cannot establish the cause of the building rejection or validate a change to its solver."
            )
Path("Proof").mkdir(exist_ok=True)
path = Path("Proof/note0.docx")
doc.save(path)
for i, (marker, msg, title, url) in enumerate(notes, 1):
    next_file = Path(f"Proof/note{i}.docx")
    subprocess.run(
        [
            sys.executable,
            str(Path(sys.argv[1]) / "scripts" / "insert_note.py"),
            str(path),
            "--kind",
            "footnote",
            "--marker",
            marker,
            "--text",
            msg,
            "--out",
            str(next_file),
        ]
        + (["--link-text", title, "--link-url", url] if title else []),
        check=True,
    )
    path = next_file
path.replace("M6_Kobe.docx")
