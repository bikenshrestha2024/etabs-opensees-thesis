# Coupling beams are beam elements in every analysis

25 December 2026. Decision of the project owner: the coupling beams are modelled with beam elements in the linear and in the nonlinear analysis. Research output, not a design approval.

## Why the shells were replaced

The linear model had two wall shell panels above each door, with the beam factor 0.35 of NBC 105:2025 Table 3-1 (printed p. 19). For one beam of 2.0 m span, 1.5 m depth and 0.6 m width this gives about 1,650 kN/mm. The beam element of the nonlinear model has 700 kN/mm. The linear analysis therefore gave the coupling beams too much force, above all axial force, and the bars designed for it were heavier than needed. The two analyses also described the same beam in two ways.

NBC 105:2025 §3.4 (printed p. 18) asks for a rational analysis of the elastic bending and shear stiffness of cracked members. Table 3-1 is the fallback.

## Best practice

| Source | Place | What it says |
|---|---|---|
| PEER Report 2017/06, Tall Buildings Initiative v2.03 | Table 4-3, printed p. 4-24 | Coupling beams, conventional or diagonal bars: axial 1.0 EcAg, bending 0.07(ℓ/h) EcIg up to 0.3 EcIg, shear 0.4 EcAg. Same values for the service level linear and the MCE nonlinear model |
| ASCE/SEI 41-23, doi 10.1061/9780784416112 | §7.5.1, printed pp. 130–131 | Linear analysis: beam element with bending and shear deformation |
| ASCE/SEI 41-23 | §7.6.1, printed p. 131, and C7.5.1, printed p. 479 | Nonlinear analysis: solid, shell or beam-column elements with loss of shear strength and stiffness. Beams with diagonal bars are represented adequately by beam elements |
| ASCE/SEI 41-17, doi 10.1061/9780784414859 | §10.7.2.1, printed p. 168 | Coupling beams: beam element with bending and shear deformation |
| LATBSDC 2023 | Stiffness table, PDF p. 23. Limits, PDF p. 78 | Effective stiffness for the same members. Chord rotation limits for diagonal and conventional bars |
| OpenSees documentation | `ElasticTimoshenkoBeam`, `zeroLength`, `Pinching4` | A beam element with shear areas, and a spring between two nodes at one place that can hold the shear hinge |

## The model

- Two `ElasticTimoshenkoBeam` elements in line at mid-depth of the beam, 0.0933 EcIg, 0.4 EcAg and 1.0 EcAg for the span to depth ratio 1.33.
- A `zeroLength` spring at midspan. It is rigid in the linear analysis and holds the shear hinge with pinching in the nonlinear analysis.
- Links pass the end moment and the end shear to the edge of the pier. An embedded tie passes the shear once.
- The same elements serve gravity, ESM, MRSM, drift and P-Delta, the Rayleigh period, elastic histories and NLTHA.
- Every model with at least two panels above each door gets these beams without a setting: M0 to M6 and the saved ETABS project. The first worked example has one panel per door and keeps its shells.
- `OPENSEES_LINTEL_BEAM_HINGE=OFF` builds the earlier shells for a comparison. A design and an elastic history refuse saved results of the other kind.
- The diagonal bars carry the shear and the axial force of the same combination at the same beam end (NBC 105:2025 Annex A §5.5(2), printed p. 79). The two largest values of different combinations were added before.

`ElasticTimoshenkoBeam` reads the inertia about local y before the inertia about local z. The OpenSees manual lists them the other way round. One beam solved in OpenSees gives 700,470 kN/m with the order used here, equal to the hand value 1 / (ln³/(12EI) + ln/(0.4EA)).

## Checks

Period and base shear of the static method in X. The coupling beams stand in the X walls. In Y the period limit of the code, 1.922 s, decides in every layout, so the base shear does not change. In X the limit is 1.981 s.

| Layout | ULS period, shells | ULS period, beams | ULS base shear, shells | ULS base shear, beams |
|---|---:|---:|---:|---:|
| M0 | 1.951 s | 1.981 s | 24,879 kN | 24,494 kN |
| M1 | 1.818 s | 1.932 s | 26,717 kN | 25,139 kN |
| M2 | 1.951 s | 1.981 s | 24,899 kN | 24,523 kN |
| M3 | 1.773 s | 1.892 s | 27,423 kN | 25,701 kN |
| M4 | 1.859 s | 1.965 s | 26,170 kN | 24,759 kN |
| M5 | 1.743 s | 1.871 s | 27,954 kN | 26,038 kN |
| M6 | 1.846 s | 1.958 s | 26,427 kN | 24,907 kN |

Forces of the static method and the response spectrum, beam elements divided by shells:

| | M1 | M2 | M3 | M4 | M5 | M6 |
|---|---:|---:|---:|---:|---:|---:|
| Shear of the coupling beams, mean of the storeys, ESM | 0.93 | 0.97 | 0.90 | 0.90 | 0.87 | 0.88 |
| Axial force of the coupling beams, mean of the storeys, ESM | 0.57 | 0.62 | 0.56 | 0.59 | 0.56 | 0.58 |
| Shear of the X walls in storey 2, ESM | 0.86 | 0.90 | 0.85 | 0.86 | 0.85 | 0.86 |
| Shear of the X walls in storey 2, MRSM | 0.85 | 0.89 | 0.85 | 0.86 | 0.84 | 0.85 |
| Largest shear of one pier, ESM | 1.01 | 0.98 | 1.02 | 0.98 | 1.02 | 0.98 |

- The horizontal forces of M1 are in balance at every storey.
- The solved model of M1 holds 100 coupling beams as beam elements and none as shells.
- One wall with one door gives the hand value of the stiffness, see [the test](../source/tests/test_coupling_beam_parts.py.md).

Nonlinear trials of M1 with the bars that follow from these forces: more beams yield, the largest rotation is 3.9 mrad and strength loss starts at 35 mrad. The wall shear falls by only 2%, so the old shells were not the cause of the high wall shear. Numbers in the [note on wall shear](20261225_WALL_SHEAR_NLTHA/README.md).

## New common design

The common bars of M0 to M6 were designed again from these forces. No member size changed and the bars stay the same in all seven layouts. Every concrete member, brace and damper is satisfied.

The first pass left four braces of M1 at 1.02, all at storey 12. The storey forces moved from the coupling beams to the braces, and the summary did not count the braces. Two corrections followed:

- The summary counts the braces of every layout.
- A brace buckles between the faces of the beams that hold its ends, 3.57 m of the 4.84 m between the joints. The basis is in [the design guide](../source/components/nbc105/reinforcement_design.py.md), with NBC 105:2025 Annex B §1, printed p. 82, and ASCE/SEI 41-17 §9.5.2.3.2, printed p. 125. The highest use of a brace is now 0.97 in M1 and 0.83 or less in M3 to M6.

This length assumes gusset plates and pinned ends. The supervisor should confirm it with the connection drawing.

## Still open

- The rule of PEER Table 4-3 comes from tests with span to depth ratios of 2 and more in most cases. The beams here have 1.33.
- The pinching value comes from one small test. See [the pinching guide](../source/components/sections/coupling_beam_hinge.py.md).

[REF L046 PEER TBI Guidelines v2.03 Table 4-3, printed p. 4-24] · [REF NBC105-2025 §3.4, printed pp. 18–19] · [REF ASCE/SEI 41-23 §7.5.1, printed pp. 130–131]
