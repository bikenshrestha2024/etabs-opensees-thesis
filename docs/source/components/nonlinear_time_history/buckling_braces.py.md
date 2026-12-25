# Steel braces that buckle

[Source](../../../../components/nonlinear_time_history/buckling_braces.py) · [Test](../../tests/test_buckling_braces.py.md) · [Runner](damped_outrigger.py.md) · [Brace values](../sections/steel_brace_models.py.md)

Used by the `NONLINEAR_RC` level for every steel brace that stays in the model: outrigger, belt and cap braces. Earlier runs used an axial bar that yields at the same force in tension and compression, so a brace could never buckle.

## Model

- Each brace is two force-based fibre members with three integration points each, in corotational geometry.
- Midspan camber is 0.1% of the length, the upper end of the published range. It lies out of the plane of the frame.
- The square tube is rebuilt from the area and second moment of area of the ETABS section.
- `Steel02` carries the yield strength of the run (345 MPa by default) and the ETABS modulus. The shape parameters come from the same report, where they belong to one pipe specimen.
- Stiff springs join both ends to the frame and pass no bending, as the ETABS end releases do.
- Braces are placed before gravity and get no Rayleigh damping. Host braces of dampers are removed first.

Source: L053, Uriz and Mahin (2008), PEER 2008/08, chapter 4. No value comes from another paper.

## Check on one 350×350×16 brace, 7.1 m long

| Quantity | Model | Reference |
|---|---|---|
| Axial stiffness | 587,300 kN/m | EA/L 589,100 kN/m |
| Peak compression | 6,480 kN | 5,910 kN (AISC 1993 column curve, L053 Eq. 7.1) |
| Peak tension in cycles to 50 mm | 7,500 kN | Yield 7,220 kN |

After buckling the compression force falls to about 2,000 kN at 80 mm shortening. In a repeated cycle the brace no longer reaches its first buckling load. The peak is 10% above the column curve because the model has camber but no residual stress.

## How far a brace may deform

`deformation_limits` gives the axial deformation at the buckling load and at tension yield, and how far a brace may go beyond them. NBC 105:2025 §9.3.3.2, printed p. 48, asks for the limits of a material standard and names none, so FEMA 356 (2000), Table 5-7, printed p. 5-44, is used at life safety for primary braces.

| Direction | Plastic deformation | Tube |
|---|---|---|
| Shortening | 4 times the buckling deformation | width / wall up to 90/√fy, fy in ksi |
| Shortening | 1 time the buckling deformation | width / wall from 190/√fy |
| Extension | 7 times the yield deformation | all |

Between the two widths the value is interpolated, as the table says. With fy 345 MPa:

| Tube | Width / wall | Allowed shortening after buckling |
|---|---|---|
| SHS 400 × 400 × 16 | 25.0 | 1.4 times |
| SHS 400 × 400 × 20 | 20.0 | 2.5 times |
| SHS 350 × 350 × 20 | 17.5 | 3.0 times |

A thin wide wall buckles locally, and the model does not show that. The limit of the table stands for it. The buckling load is the one of the nominal yield stress, which gives a smaller deformation than the expected stress and is on the safe side.

Source read for this table: Federal Emergency Management Agency (2000), *Prestandard and Commentary for the Seismic Rehabilitation of Buildings*, FEMA 356, §5.5.2.3.2, p. 5-28, and Table 5-7, p. 5-44, <https://www.nehrp.gov/pdf/fema356.pdf>.

## Limits

- Local buckling of the tube wall and fracture are not modelled. Check the peak shortening and the midspan strain of a run before using its brace forces.
- Two members per brace give the overall response. They do not give local strains for a fatigue check.
- Gusset plates, beam midpoint joints and connections are not modelled or designed.

`Buckling_Braces.json` in the run folder lists the size, camber, slenderness, yield force and buckling force of each brace. `Brace_History.csv` gives the axial force and the change of length between the frame joints. `--braces YIELD_ONLY` keeps the earlier axial bar.

The section reconstruction, member installation and extension functions reference this model description. The linear placement sweep uses elastic members and cannot establish buckling resistance.
