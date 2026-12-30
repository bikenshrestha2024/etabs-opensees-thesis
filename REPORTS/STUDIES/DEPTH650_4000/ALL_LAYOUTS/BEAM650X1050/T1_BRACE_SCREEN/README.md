# M5 brace changes with the smaller Trial 1 beams

[Excel](Brace_screen.xlsx) · [Word](Brace_screen.docx) · [Options](Summary.csv) · [Beam zones](Zones.csv) · [Partial Gorkha readings](Partial.csv) · [Calculation](../../../../../../docs/validation/20261230_OUTRIGGER_BEAMS/brace_sensitivity.py)

Keep CHS 406.4 × 20 mm as the numerical control. The two M5 runs use that same brace. The 1,168 to 1,250 mm square sections shown in Studio are assigned inputs to the L5R40 comparison. The original and common Trial 1 models both use 28 receivers of 950 × 1,150 mm at each of storeys 13 and 25. The two Trial 1 reinforcement schedules differ. No increase has been applied to a model or to the queue.

## What changes if the tube wall increases

This calculation holds the M5 Trial 1 common gravity, linear actions, torsion and longitudinal reinforcement fixed. The angle of the inverted V and the 4.84149 m brace length stay fixed. At 30% retained compression, keeping the 406.4 mm diameter and going from 20 to 21 mm wall thickness increases the modelled compression resistance by 4.67% and the expected downward force at the beam by 4.73%. It pushes 26 of 56 receivers over the existing link area limit. All 74 affected zones are on storey 25. Beam 577 governs. The sheet lists each changed zone and its existing links.

| Tube (mm) | Resistance per brace (kN) | Pair pull (kN) | Peak flexure D/C | Peak link area D/C | Zones at 75 mm | Beams over after change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 406.4 × 20 | 6,839 | 5,752 | 0.9043 | 0.9862 | 0 | 0 |
| 406.4 × 21 | 7,159 | 6,024 | 0.9466 | 1.0376 | 74 | 0 |
| 406.4 × 22 | 7,476 | 6,295 | 0.9886 | 1.0888 | 106 | 0 |
| 419.1 × 20 | 7,113 | 5,941 | 0.9337 | 1.0220 | 62 | 0 |
| 457 × 20 | 7,927 | 6,506 | 1.0214 | 1.1286 | 110 | 40 |

The 21 mm candidate keeps the outside diameter. The 419.1 × 20 alternative needs fewer link changes if diameter can vary. The sizes are numerical parameters. No supply assumption enters the comparison. For each trial the link pitch changes from 100 to 75 mm only where the initial area, outer leg or pitch ratio exceeds unity. The 21 mm case then has a peak area ratio of 0.9876. Closer spacing cannot remedy an excessive concrete stress or flexural demand.

**Sensitivity to brace buckling is decisive.** At zero retained compression, each option leaves all 56 beams over a limit, including the control. The 21 mm case reaches 1.348 for flexure and 1.272 for stress. [ANSI/AISC 341-22 §F2.3](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf) gives a maximum post-buckling value of 30% for its SCBF analysis. Here that value is a supplementary assumption. The actual residual force at peak imbalance can differ. [NBC 105:2025 Annex B §6.1](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=116) calls for brace yielding or post-buckling before beam or column yielding or buckling in the covered system. These ratios alone cannot establish that sequence in the hybrid model.

## What Gorkha XY has shown so far

These partial readings use 112 braces at 56 apexes. The recorded window starts at 41.785 s and lasts 7.5 s. The method projects the signed axial forces from the same saved step onto the original vertical direction of each leg, then adds the two components. A positive result is a downward pull. This omits end shear in the bent braces and represents a comparison of axial components. Independent axial peaks are recorded separately.

| Run | Elapsed time included | Rows | Largest downward pull | Storey | Record time |
| --- | --- | ---: | ---: | ---: | ---: |
| Original Trial 1 | 0–4.30 s | 1,724 | 318.86 kN | 13 | 45.9175 s |
| L5R40 | 0–4.30 s | 1,723 | 427.71 kN | 13 | 45.3700 s |
| Original Trial 1 only | 0–6.55 s | 2,686 | 2,652.79 kN | 13 | 47.3750 s |

The first two rows use the same duration. Adaptive time steps give different sample counts. For the longer Trial 1 prefix, legs 1232 and 1233 carry −3,058.36 and +6,438.21 kN together at peak pull. The project shortening, extension and fracture-range ratios peak at 0.2512, 0.0000 and 0.1773 over this prefix. The extension ratio counts only movement beyond the model yield reference. These partial readings do not establish the need for larger braces. Compare completed intervals, including concurrent beam forces and inelastic deformations, before deciding. The common Trial 1 input has a different bar assignment from the original run. Its response remains open.

## Reproduction and limits

Run the [read-only script](../../../../../../docs/validation/20261230_OUTRIGGER_BEAMS/brace_sensitivity.py) with the study outputs and an empty destination. It uses [receiver geometry](../T1_NBC/Receivers.csv) and checks span, gravity and the original pair force against the M5 linear export. It matches 168 common cage IDs to the prepared nonlinear model. It checks the two tension faces, shear with torsion, stress, outer legs and link spacing and reuses the project section curves for Fe550 bar flexure with M45 concrete. Stirrup stress uses the project cap of 415 MPa. The mechanism uses zero beam axial load, the project end moments with opposed span weights, and the midspan moment. Flexure D/C is repeated across the three zones of a beam. The beam count uses each member once.

- Model SHA-256 `d6c705a1ad73f9104601df96e5c2769df89ef9ba6430c8e64f73026c79ea4c2d`
- Common reinforcement SHA-256 `88c2847c966ae2ffb71a93ef4c3447ffebdac7c7aeb0cbefdca645b60d79d3c2`
- M5 linear table SHA-256 `995ced998d098c1edb832910dfe7d3b4b66f0a20e02ca704a55105721d59cbc4`

The standard Depth650 section checker rejects the separate Trial 1 study identifier. The comparison uses the saved trial bindings and direct cross-checks only. No changed model was run. A new section would change self-weight, stiffness, redistributed loads and cyclic response. The scope excludes approval of the building and retains the [separate column and irregularity questions](../TRIAL1_M0_M6/README.md).
