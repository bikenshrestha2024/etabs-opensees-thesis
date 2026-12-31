# Unconfined and confined strengths of the members

[Source](../../../../components/nbc105/member_strengths.py) · [Test](../../tests/test_member_strengths.py.md) · [Size report](sizing_schedule.py.md) · [Sections of the nonlinear model](../nonlinear_time_history/designed_reinforcement.py.md)

The same member shows different strengths in different checks. This page says which number belongs to which check, and gives all of them from one place.

| Strength of M45 concrete | Value | Used by |
|---|---:|---|
| Cube strength fck | 45 MPa | The name of the grade |
| Design stress 0.67 fck / 1.5, IS 456:2000 §38.1(c) | 20.1 MPa | Gravity, static method and response spectrum method |
| Cylinder strength 0.8 fck, without hoops | 36 MPa | Nonlinear model: cover of beams and columns, web of the walls |
| Cylinder strength inside the hoops, Mander et al. (1988) | from the hoops of each member | Nonlinear model: core of beams, columns and wall ends |

NBC 105:2025 Annex A §5.4 asks for the limit state strength and prints no section strength. The project takes it from IS 456:2000.

Every table names the kind of strength. [Cube or cylinder](../sections/concrete_grade.py.md#cube-or-cylinder) lists which code uses which.

## Tables

`concrete_rows(design)` gives one row for each member type and size: the four strengths, the strain at the peak, and the strain at which the concrete is lost. A range means that the members of this size have different hoops. The values come from the functions that build the nonlinear sections (`beam_section`, `column_section`, `frame_core`, `wall_end_core`), so the table cannot differ from the model.

`moment_rows(design)` bends the governing beam and column of every size in OpenSees at constant axial force. It does this twice with the same bars, once with plain concrete in the core and once with confined concrete. A column size also gets the column with the largest compression.

It also gives the axial strength without moment: the whole section with plain concrete, and the confined core alone with its bars. A design row that names the place of every bar is bent with those places. A row from a verified bar pack brings the section of the model as `model_section`, and the tables use it unchanged.

| The curve ends when | Plain | Confined |
|---|---|---|
| Concrete | reaches 0.0035 in the outer fibre, IS 456:2000 §38.1(b) | reaches the crushing strain of the core at the edge of the hoops |
| A bar in tension | reaches 0.05, ASCE/SEI 41-17 §10.3.3.1, p. 149 | the same |

Yield is the first bar at its yield strain, or 0.002 in the outer concrete. Curvature ductility is the last curvature over the curvature at yield.

Both tables are in the Excel and Word files of the [size report](sizing_schedule.py.md), sheets **Concrete strengths** and **Moment strengths**. The concrete table is also on the page **All element sizes** in the GUI and both Studios.

## Limits

- The web of a wall has no closed hoops, so it stays unconfined.
- The hinge of a coupling beam counts its diagonal bars alone. The confined strength inside the diagonals is for information.
- Mander et al. assume that every bar counted is held by a hoop leg.
- Nominal grades are used. Guidelines for performance assessment use expected strengths, which are higher.
- Bending only. Shear, bar buckling and splices are checked elsewhere.
- Research output, not a design approval.

## Sources

- NBC 105:2025 Annex A §§4.1–4.3, pp. 60–70, and §§5.2–5.5, pp. 76–80.
- J. B. Mander, M. J. N. Priestley and R. Park, *Theoretical Stress-Strain Model for Confined Concrete*, Journal of Structural Engineering 114(8) (1988) 1804–1826, [doi:10.1061/(ASCE)0733-9445(1988)114:8(1804)](https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)).
- IS 456:2000 §38.1.
- ASCE/SEI 41-17 §10.3.3.1, p. 149.

## Review 57

The displayed confined strengths follow the same optional cross-tie diameter and Concrete04 validity checks as the designed frame section. The report distinguishes the unconfined input, confined peak and material cutoff.
