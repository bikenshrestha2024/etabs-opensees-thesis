# P28 beam reinforcement, independent frame and joint checks

[Source](../../../../components/nbc105/p28_beam_verify.py) · [Tests](../../../../tests/test_p28_beam_verify.py) · [Prior beam proposal](p28_joint_bars.py.md) · [Frame model](frame_quarter.py.md) · [Section checks](rc_section_design.py.md)

**Two possible schedules, neither adopted.** Common reproduces the trial face and transverse reinforcement from `P28_joint/Bars/Beams.csv`. Reserve keeps at least that face area, targets 1.025 times the concurrent beam axial, moment and torsion actions when selecting bars, and tightens heavily used hoops. The factor is a research choice. All checks below use the original unscaled actions. Reserve changes faces in 1,006 zones and ties in 140 zones relative to Common. Both retain the saved columns and column hoops.

Run in a clean process using the project environment. The isolated frame solver clears its own OpenSees domain.

```python
from pathlib import Path
from components.nbc105.p28_beam_verify import build
root = Path("../outputs/Common480_SHS350x16_R90x14_P28")
build(root, root / "REPORTS/ALL_LAYOUTS/P28_detail/Beam")
```

## Results

| Check | Common | Reserve |
|---|---:|---:|
| Whole-building beam peak | 0.999910 | 0.975413 |
| Independent 25% frame beam peak | 0.959199 | 0.940951 |
| Independent frame with gravity sway, beam peak | 0.999868 | 0.975124 |
| Beam hoop envelope | 0.999904 | 0.969174 |
| Whole-building column peak | 0.619379 | 0.619379 |
| Independent frame with gravity sway, column peak | 0.450745 | 0.450745 |
| Minimum non-roof column to beam moment ratio | 2.032532 | 2.032532 |

The load basis is the P28 batch `20261226_105000_396531`. The 25 sets comprise the baseline and B90P90 and B75P75 for all seven layouts, plus the two mixed stiffness cases in M1 and M6. For each set there are 25 full-system rows and eight signed earthquake pairs each in the first- and second-order isolated frame. ULS ESM remains a comparison. MRSM governs the dynamic design. Serviceability force screens alone cannot establish cracking and deflection performance.

## Reading the evidence

- `*_Checks.csv` records the 25% targets, gravity weight, equilibrium error and peaks for the full frame and the two independent-frame runs. OpenSeesPy uses 18 column bases from the 32 physical supports, 450 columns and the 500 spans with columns at both ends. In each axis the target is one quarter of the larger ESM and scaled eccentric MRSM demand. The P–Delta sensitivity applies seismic weight to the swayed frame and subtracts the gravity-only response before recombination. It is separate from the whole-building IS 16700 initial case.
- `*_Beams.csv` reports 1,750 zones. Face entries give count, diameter in mm and number of layers. The hoop envelope includes the gravity plus plastic sway contribution, analysis shear and maximum absolute torsion. Face area, half and quarter steel rules, nominal clear spacing and pitch are screened. The 550 one-sided column terminations use the project's [stub geometry](size480_cages.py.md). The largest projected extension is 325 mm. Using gross 480 × 1,000 mm extensions at 25 kN/m³ gives 1,710.6 kN for Common or 1,719.6 kN for Reserve before overlap deductions. Those loads have not been added. Confirm actual hook paths, wall terminations, splices, anchorage and congestion before deciding on stubs.
- `*_Columns.csv` and `*_Joints.csv` envelope the common frame. The 900 joint directions include 36 roof exemptions from the moment ratio only. The nominal joint check uses the face-dependent concrete strength. The supplementary `no_credit_use` considers all beam side bars and drops favorable column shear. Its peak is 0.783852. Assuming also that the framing beams provide no confinement raises four directions above the saved hoop area. The trial of eight 12 mm legs at 75 mm spacing over 1,000 mm supplies 13 layers for an area check only. Confirm confinement, detailing, joint width and leg placement. These changes have not been issued to the model.
- `Summary.csv` identifies the input schedule hash. The frame checks do not establish adequacy of plate transfer, brace connections, dampers or nonlinear histories.

## References

The Department of Urban Development and Building Construction's [NBC 105:2025, Seismic Design of Buildings in Nepal](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=95) provides §1.3, printed p. 3, Table 3-1, p. 19, §7.5, p. 41, and Annex A §§4.1–4.4, pp. 60–74. The page image for Eq. 4.4.2(b) on p. 72 has the symbol ≮. Use the larger of the Eq. 4.4.2(a) value and column depth less cover when checking horizontal projection. Also check the 12-bar-diameter hook, Figs. 4-11 and 4-12, and §4.5 splice restrictions. Section capacities follow the project implementation of BIS IS 456:2000, *Plain and Reinforced Concrete — Code of Practice*, §§38–41 and Tables 19–20.


## Individual bar alternatives for Reserve columns

Run `build_single(root, out)` from the same module with `out = root / "REPORTS/ALL_LAYOUTS/P28_detail/Beam"` after generating the Reserve tables. The comparison writes only `Single_Summary.csv`, `Single_Checks.csv`, `Single_Columns.csv` and `Single_Joints.csv`. It preserves 330 single-bar column rows and replaces 120 rows with pairs or corner groups. It checks each alternative against all 1,025 gravity and earthquake pair rows, rebuilding the concrete section interaction from the individual steel coordinates. Dimensions are in mm. The section model uses 40 cover and a 16 hoop allowance.

| Option | 1,100 square | 1,250 square | Peak biaxial use in 120 changed columns | Minimum clear gap there | Reduced steel area |
|---|---|---|---:|---:|---:|
| D36 | 40 D36 | 48 D36 | 0.59685 | 55.83 | 120 |
| D40 | 36 D40 | 40 D40 | 0.59081 | 65.33 | 120 |
| Area | 32 outer D40 + 8 inner D36 | 40 outer D40 + 8 inner D36 | 0.55811 | 69.80 | 0 |
| Redistribute | 44 outer + 16 inner D32 | 44 outer + 12 inner D36 or 52 outer + 20 inner D32 | 0.56002 | 53.08 | 0 |

**Redistribute** preserves each original count, diameter and steel area, with maximum steel ratio 3.9880%. Place one square perimeter at 56 + half the bar diameter from the surface and another 130 farther inward. Space centres equally on each side, sharing the corner bars. The 1,250 options follow the original 56 D36 or 72 D32 schedule. In the Area option, two additional bars per face lie at the third points, also inset 130. Gap screens use the project's larger of 1.5 bar diameters and 40. These are longitudinal coordinates only. The transverse reinforcement screen uses the outer link envelope. Inner restraint, physical cross-tie paths, anchorage and beam conflicts require separate detailing.

Across all 450 columns, the common peak bending use is 0.61938 and the minimum non-roof hierarchy ratio is 2.03253. The four reduced-confinement joint directions persist at nodes 1204, 1205, 1237 and 1238 in Y at elevation 45.6 m. Their alternate tie area ratio is 0.71985. Neither the comparison nor the first-order strength model verifies cyclic response.

NBC 105:2025 Annex A §§4.2.2–4.3, printed pp. 65–70, govern longitudinal and transverse column reinforcement. Table 4.3 and §4.5.1, pp. 74–75, give a 36-diameter tension development screen for Fe500 in M45. A D40 lap needs at least 1,440 mm, exceeding the central half of the nominal clear column height of 1,400 mm. All 120 changed rows with D40 have this flag. The D32 and D36 lengths clear that one screen. The trial lap pitch in the CSV uses Eq. 4.5.1 with equal bar and transverse steel grades. It is not the saved middle spacing. Check end exclusions, expected yield regions, staggering, the 50% area limit, confinement and any mechanical coupler qualification before adoption.
