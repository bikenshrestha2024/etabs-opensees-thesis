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

## Ribs on the tube

`rib_section` adds one flat rib along the middle of each face over the full length. The tube keeps its size. The model of a ribbed brace holds the whole steel area in `A`, `Iy` and `Iz` and the rib in `ribs_m` (depth, thickness). `source_tube` takes the ribs out again, so the tube is still rebuilt from its own area and stiffness, and `add_brace` puts tube and ribs in the fibres.

A rib halves the free width of the wall it stands on. `deformation_limits` therefore halves the ratio of width to wall. For SHS 350 × 350 × 20 it falls from 17.5 to 8.75, and for SHS 350 × 350 × 16 it becomes 10.9. The allowed shortening is then 4 times the buckling deformation, the value of a stocky wall in FEMA 356 Table 5-7, p. 5-44. **That table does not name ribs. Counting the free width between corner and rib is a judgement of this project and needs the approval of the supervisor.** The rib must be stiff enough to hold the wall and must be welded over the full length.

The worst brace of the M1 building runs, 1232 in the Northridge record, was driven again through the movement it had in the building (36.5 mm shortening):

| Brace | Steel area | Peak compression | Use of the shortening limit |
|---|---|---|---|
| SHS 350 × 350 × 20, plain | 26,400 mm² | 8,710 kN | 1.27 |
| SHS 350 × 350 × 20, ribs 100 × 12 mm | 31,200 mm² | 10,334 kN | 0.94 |
| SHS 350 × 350 × 16, ribs 100 × 14 mm | 26,976 mm² | 8,950 kN | 0.94 |
| SHS 350 × 350 × 16, ribs 90 × 14 mm | 26,416 mm² | 8,758 kN | 0.94 |

Ribs on the 20 mm tube make the brace 19% stronger. NBC 105:2025 Annex B §6.1, printed p. 93, asks the braces to give way before the beams and columns beside them, so those members must then carry more. In the ESM and MRSM design of M3 with that brace, 10 columns at storey 12 are too small (up to 1.25 times their strength) and one wall pier reaches 1.05. The 16 mm tube with ribs of 90 × 14 mm has the area of the plain 20 mm tube. It gives the same shortening limit and leaves the beams and columns with the same force.

The rib size is bounded on both sides. With 100 × 14 mm the storey with the braces becomes stiffer, and storey 12 of M3 falls from 0.6996 to 0.6955 of the stiffness of the storey above in the X direction (limit 0.70, NBC 105:2025 §5.4.1.2, printed p. 33). M5 also falls below the limit. With 88 × 14 mm the braces of M1 reach 1.00 of their buckling strength. A thickness of 14 mm keeps the rib itself from buckling: 90/14 = 6.4 is below 8.4 √(250/345) = 7.15, the limit of a plastic welded outstand in IS 800:2007 Table 2, printed p. 18.

The Gorkha record shortens brace 1232 of M1 by 39.3 mm. Alone it uses 1.03 of the limit with ribs and 1.39 without. The mean of the records decides (NBC 105:2025 §9.3.3, printed p. 47).

## Limits

- Local buckling of the tube wall and fracture are not modelled. Check the peak shortening and the midspan strain of a run before using its brace forces.
- Two members per brace give the overall response. They do not give local strains for a fatigue check.
- Gusset plates, beam midpoint joints and connections are not modelled or designed.

`Buckling_Braces.json` in the run folder lists the size, camber, slenderness, yield force and buckling force of each brace. `Brace_History.csv` gives the axial force and the change of length between the frame joints. `--braces YIELD_ONLY` keeps the earlier axial bar.

The section reconstruction, member installation and extension functions reference this model description. The linear placement sweep uses elastic members and cannot establish buckling resistance.
