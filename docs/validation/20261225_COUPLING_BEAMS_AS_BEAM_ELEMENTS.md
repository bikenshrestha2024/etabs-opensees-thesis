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
- `OPENSEES_LINTEL_BEAM_HINGE=OFF` builds the earlier shells for a comparison. A design and an elastic history refuse saved results of the other kind.
- The diagonal bars carry the shear and the axial force of the same combination at the same beam end (NBC 105:2025 Annex A §5.5(2), printed p. 79). The two largest values of different combinations were added before.

`ElasticTimoshenkoBeam` reads the inertia about local y before the inertia about local z. The OpenSees manual lists them the other way round. One beam solved in OpenSees gives 700,470 kN/m with the order used here, equal to the hand value 1 / (ln³/(12EI) + ln/(0.4EA)).

## Checks

@@CHECKS@@

## Still open

- The rule of PEER Table 4-3 comes from tests with span to depth ratios of 2 and more in most cases. The beams here have 1.33.
- The pinching value comes from one small test. See [the pinching guide](../source/components/sections/coupling_beam_hinge.py.md).

[REF L046 PEER TBI Guidelines v2.03 Table 4-3, printed p. 4-24] · [REF NBC105-2025 §3.4, printed pp. 18–19] · [REF ASCE/SEI 41-23 §7.5.1, printed pp. 130–131]
