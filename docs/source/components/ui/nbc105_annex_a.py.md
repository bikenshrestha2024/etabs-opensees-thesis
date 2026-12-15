# NBC 105:2025 Annex A reinforced concrete detailing

Open Annex A from the converter’s NBC menu, Module 37 or the Analysis selector in either linked OpenSees Studio edition. The shared view calls the [Annex A rule module](../nbc105/annex_a_rc_detailing.py.md) through the existing [NBC dispatcher](../nbc105/dispatch.py.md). The [official second revision](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=76) begins Annex A on printed page 53 and ends on printed page 80.

| Calculator | Source | Input evidence |
|---|---|---|
| Materials | A.2, printed p. 58 | Building height, declared grade, actual reinforcement test strengths and high-strength TMT elongation evidence where applicable |
| Rectangular column confinement | A.4.2.2–4.3, printed pp. 65–69 | Member geometry, cover to hoop, bar schedule, leg spacing and material certificates |
| Special wall detailing | A.5.1, printed p. 76 | Coupling classification, wall dimensions, bar schedule and stress for the curtain trigger |
| Wall shear | A.5.2, printed pp. 76–77 | Factored shear, web and effective depth, materials and reinforcement |
| Wall boundaries | A.5.3, printed p. 78 | Gross elastic gravity-plus-earthquake compression, lower-storey boundary status and steel ratio |
| Coupling beam trigger and area | A.5.5, printed pp. 78–80 | Seismic shear stress, dimensions, factored action and angle, bar grade and calculated development length |
| Wall openings | A.5.6, printed p. 79 | Interrupted and replacement bars, extension and critical shear plane checks |
| Horizontal construction joints | A.5.7, printed p. 80 | Factored joint shear, signed axial force, area and steel strength |

A.5.5.2 specifies 100 mm maximum confinement spacing in the text. Figure 5-1 labels 350 mm perpendicular to the diagonal bars. The calculator reports the written requirement and links the figure for independent detailing review. A.4 beam, joint and splice provisions, circular column confinement, full force resistance and drawing review remain project evidence checks.

The JSON records the named operation, entered inputs and applicable defaults, results, evidence reference and printed page. Units are explicit in the input fields. Ratios are fractions except elongation, which is a percentage. The calculator evaluates supplied evidence without editing the linked structural model or applying values to its material definitions.
