# Twenty beam spans at the upper ends of brace pairs

**Fixed-action trial only.** The 28 flags reduce to zero under the project’s capped brace-force assumption with the additional 5% pull allowance. The uncapped check and the lower residual-strength sensitivity still fail. The production model and the schedule for nonlinear analysis remain unchanged.

## Why 28 flags appeared

The 235303 baseline and the higher-demand trial are distinct. The current project residual share of 0.54 gives an unbalanced share of 0.46. Increasing that unbalanced action by 5% gives 0.483 and leaves 0.517. The [replayed cases](Options.csv) also retain 1.05 factors on linear bending and on the largest of analysis shear, end-capacity shear and the apex reaction including gravity. Peak torsion is added separately. These are study allowances. The 28 failures belong to the higher-demand trial, across 20 beam objects and 60 end or middle zones. They exceed the project concrete limit of 4.0 MPa even with the shear reinforcement redesigned. The limiting stress came from axial brace action projected vertically and applied at the inverted-V intersection, combined conservatively with the torque envelope. Additional links alone cannot increase the concrete limit.

The [layout list](Layouts.csv) counts actual active steel pairs on these 20 spans. Only M1, M3 and M5 supply those pulls. A recorded M2 flexural combination can still govern one common bar selection. Every layout uses the same dimensions and bars in this trial.

## Candidate for reassembly

| Level | Beam objects, entire span |
|---|---|
| 13 | 287, 295, 303, 311, 321, 331, 379, 387, 395, 403 |
| 25 | 518, 519, 520, 521, 522, 523, 528, 529, 530, 531 |

- Widen only these beams symmetrically by 25 mm on each side, to 600 × 1,000 mm. Keep M45, Fe500, the ceiling and soffit elevations, column dimensions, openings and centreline locations unchanged. Use the B550 replay schedule elsewhere, which itself includes the reserve allowances. It differs from the production bars.
- Provide 16Ø25 on the top and 16Ø25 on the bottom, each face in two layers of eight throughout the span. Provide two Ø16 intermediate side bars on each side. Use 30 mm clear cover and four-legged Ø12 links at 75 mm throughout, first link within 50 mm of each joint face. The trial assumes hooks engage peripheral bars and successive cross-tie 90° hooks alternate. The longitudinal centroids are 79.5 mm from the faces. Horizontal clear spacing is 45.14 mm and vertical clear spacing 25 mm before fabrication tolerances. Confirm exposure, aggregate, tolerance, hook bends and crosstie paths.
- For an exterior M45 column joint, the Annex A §4.4.2 length for Fe500 Ø25 is 384.21 mm rounded up, with a 300 mm hook tail inside the confined core. The smallest column exceeds the 500 mm dimensional check in §4.2.1. For a fully stressed straight bar §4.4.3 Table 4.3 gives 900 mm. These numbers alone do not establish anchorage. Check every bar against orthogonal bars, receiver plates, column ties, diagonal anchors and protected regions. Wall or plate terminations require a separate check.
- The beam weight audit gives 108.1 m total clear length. The volume increase is 5.405 m³, or 135.085 kN per layout at the saved unit weight, before steel and slab overlap adjustments. Gross beam area and vertical flexural inertia on the twenty spans increase by 9.09%. Rebuild the effective stiffness, local mesh, clear lengths, connections, hinges, loads and mass and repeat gravity, modal, P-Delta, ESM, MRSM and histories before use. These are held-action section calculations. There is no ETABS equivalence, clash clearance or code approval.

## Checks

The [zone table](Spans.csv) records the actual apex node, torque, shear sources, trial stress and action ratios. In all 60 zones the apex reaction governs shear. At beam 519 END the project procedure gives (1,978.058 + 1.6 × 35.676 / 0.600) × 1,000 / (600 × 920.5) = 3.754 MPa. Peak adjusted bending use on the 20 spans is 0.949 and peak apex-mechanism use is 0.722. The design routine recalculates beam end strengths, capacity shear, columns and joints. Under the stated cap and 0.517 share it finds zero flags in 1,786 beam zones, 450 column segments and 900 joint directions, retaining the project roof exception. The minimum nonroof column-to-beam strength ratio is 1.680. Column cages remain unchanged from the replay.

The 575 mm and 600 mm minimum-steel trials also clear these flags. Their apex ratios exceed 0.996. The continuous 16Ø25 per face trial gives more reserve at the cost of joint congestion and higher member strength. Independent checks remain open.

| Separate sensitivity on the 600 mm trial bars | Result |
|---|---|
| Uncapped 2.75 factor on the project’s adjacent-member mask, original moment demands before the extra mesh allowance | 122 beam zones including 10 of the modified zones, and 36 column segments above unity |
| Residual share 0.30 on the existing nominal-yield projection | All 60 modified zones over the concrete limit, maximum 5.268 MPa. All 20 mechanisms above unity, peak 1.037 |

NBC Annex B §6.2 states the product 1.1 × 1.25 × 2.0 on the earthquake component. Its equations do not specify the project yield cap. Applicability to this mixed steel and RC system needs a documented decision. The second trial is a nominal-force sensitivity. An AISC SCBF application requires its own expected strengths, force patterns, restraints and system classification. Neither test may be used to issue an all-member pass.

## Reproduction

From the repository root at revision 47bb0457 or a compatible revision, use the project Conda Python with single-threaded BLAS and MKL in sequential mode. Run the common section check first. The second command needs the script location, the verified current study and a fresh output folder.

```text
python -B -m components.model.common_sections <study>
python -B <folder>/check_apex.py <study> <fresh-results-folder>
```

The script checks seven model and reinforcement file hashes against [the prior case manifest](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/47bb0457/docs/validation/20261227_JOINTS_AND_PILOT/Reserve/Source.csv), gathers 343 saved combination folders and verifies the separate 25% frame subchecks. Before accepting the comparison it reproduces each original flagged stress within 10⁻⁸ MPa. It reuses the project capacity functions and temporarily selects a 30 mm cover and 12 mm hoop diameter on these twenty spans. Every trial reuses existing global actions. The script writes three CSVs only. Use ordinary Python with assertions enabled.

Sections and equations checked against [NBC 105:2025, Annex A §§4.1–4.4](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=83) and [Annex B §§6.1–6.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=116). The project uses [IS 456:2000 §§38–41 and Tables 19–20 in the section module](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/47bb0457/components/nbc105/rc_section_design.py) and a separate [AISC 341-22 §F2.3 sensitivity](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=123).
