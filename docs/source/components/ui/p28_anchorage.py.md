# P28 coupling beam anchorage

[Generator](../../../../components/ui/p28_anchorage.py) · [Tests](../../../../tests/test_p28_anchorage.py) · [P28 host](r90_plated_ifc.py.md) · [Common design](../nbc105/common_design.py.md) · [Earlier flange trial](p25_rise_ifc.py.md)

**Coordination proposal only.** The original P28 straight diagonals project through the roof at all four uppermost openings. Keep the 600 × 1,500 mm concrete beam, 2 m clear span, 28 mm centred plate and all opening locations. A shallower, larger group of D20 bars fits in the roof envelope at both ends and clears the saved peak force screen. The revised bars require a separate strength, detailing and nonlinear review before adoption.

## Reproduce the overlay

Run from the repository root in the project Conda environment.

```powershell
python -m components.ui.r90_plated_ifc "../outputs/Common480_SHS350x16_R90x14_P28"
python -m components.ui.p28_anchorage "../outputs/Common480_SHS350x16_R90x14_P28"
```

The first command checks the seven saved P28 fingerprints. The second requires that matching exchange and the seven identical coupling schedules from **20261226_093822**. It rejects a changed schedule. The source hash in Anchorage.csv covers the sorted, compact JSON array of coupling beam records. The placement checks are common to M0–M6. Count each cage once per tower. This is a replay of the named schedule. The report cannot stand in for a new analysis.

The default output is `REPORTS/ALL_LAYOUTS/P28_linear/Anchorage` under the P28 model folder. For a later study use `--out` with the desired report subfolder.

- In Revit place **P28_Cages.ifc**, **P28_Plates.ifc** and one **P28_Mi.ifc** host at the same origin. Exclude old P25 overlays. The cylinders represent proposed longitudinal bars. They are IFC coordination proxies, with no native rebar schedule, tie legs or automatic adjustments.
- **Bar_axes.csv** maps the 3,124 IFC GlobalIds to diameters, straight development, endpoints and hypothetical clashes with the old jamb trial. End coordinates are in mm, with IFC lengths in m.
- **Saved_axes.csv** and **Cage_axes.csv** contain the 200 original and proposed group envelopes respectively. Positive sign ascends in X on the positive Y side of the wall, negative sign descends on the other side. These corridors also inform the proposed stud exclusion check.
- **Anchorage.csv** compares the schedules. Zero geometry flags means the checked clear envelopes fit. `release` remains open.

## Basis and placement

Government of Nepal, Department of Urban Development and Building Construction, *NBC 105:2025, Seismic Design of Buildings in Nepal*, Annex A §4.4.3 Table 4.3, printed p. 74, §5.5, pp. 78–79, and Fig. 5-1, p. 80. The supplied edition gives 36 bar diameters for straight Fe500 tension bars in M40 and higher grades. Each diagonal develops 1.5 times this length in the adjoining pier, measured along the bar from the opening face. For D20 that gives 1,080 mm at each end. The project uses M45, Fe500. See [development length](../../../../components/nbc105/reinforcement_design.py) and [diagonal area and confinement](../../../../components/nbc105/rc_section_design.py). The shear term follows Eq. 5.5.2(b). The moment-equivalent shear and additional axial force term follow the [project interpretation](../nbc105/reinforcement_design.py.md).

| One roof diagonal, four beams | Saved | Proposed |
|---|---:|---:|
| Bars | 12 D20 | 24 D20 |
| Group columns × rows | 3 × 4 | 3 × 8 |
| Inclination | 31° | 13.75° |
| Envelope width × height normal to bars, mm | 142 × 187 | 142 × 367 |
| Hoop trial | D16 at 50 mm | Two overlapping D16 hoops at 50 mm |
| Distance from envelope to roof, mm | −516.18 | 59.69 |
| Peak force ratio | 0.88714 | 0.96068 |

The uppermost beam centres are at Z = 94,250 mm. The walls are on Y = 6 and 12 m with opening centres X = 9 and 15 m. For the proposed roof cage the centres are offset by ±117 mm on Y. At each jamb the centre line extends another 1,080 cos(13.75°) mm along X. With diagonal angle θ, normal height h and development extension L, the distance to the roof is 750 − 1,000 tan θ − L sin θ − h/(2 cos θ) in mm. The 59.69 mm distance leaves 19.69 mm beyond the 40 mm cover assumption. Extra longitudinal steel volume is approximately 0.119 m³ per tower before considering hooks, links, displacement and intersections. This overlay makes no change to self-weight or stiffness in the saved models.

The proposed comparison conservatively combines the separate governing absolute axial and shear demands for each of the four archived roof beams. It uses the larger of the saved shear demand and twice the end moment divided by clear span. The original ratios retain the governing simultaneous combination. Reduced inclination increases the required steel despite a constant clear span. Each proposed group supplies 7,540 mm². Any alteration in reinforcement affects the nonlinear force and rotation relations.

## What remains open

The revised nominal envelopes sit at least 25 mm from the X plate, 416.7 mm from the perpendicular plate and 78 mm from other cage envelopes. The narrowest cover anywhere in the 100 beams is 40.059 mm. The minimum nominal gap between an outer link and the inner boundary of a wall bar strip is 10 mm. Adding the 16 mm link thickness gives 26 mm to the longitudinal bar surface. Of 200 cages, 128 have less than the project's advisory 25 mm outside the links. That count identifies places to check aggregate flow, hoop bends and execution tolerance. The strip representation omits wall crossties, individual trim bars, slab bars, lap and coupler hardware. See also NBC §5.6, p. 79 for opening reinforcement. This overlay does not address the distinct frame-beam roof ends.

The P28 analytical plate ends at the openings. It contains no P25 vertical boundary flange. Adding the prior trial jamb flanges without redesign would obstruct 3,064 of the 3,124 proposed paths using a finite capsule-to-prism test. Consequently no credit is taken for those boundaries. Steel boundary framing and connector transfer remain separate checks under [ANSI/AISC 341-22 §H6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=179) and [§H6.6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=181). Do not cut or remove structural steel based on the coordination model. Any revised edge detail must be checked again against every cage and the revised connector field.
