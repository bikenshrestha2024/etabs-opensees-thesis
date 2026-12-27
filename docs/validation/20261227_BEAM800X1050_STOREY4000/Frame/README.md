# Frame sizing at 4.00 m floor to floor

The M45 frame has 800 × 1,050 mm beams, 1,300 mm square columns and Fe550 longitudinal bars. The 25 floors reach 100 m. Clear height is 2,950 mm under an ordinary beam and 2,500 mm under a 1,500 mm header. The receiver elevations of 3.110 and 2.605 m describe local hardware. The CHS analytical length of 5 m connects work points at 3 m horizontal and 4 m vertical separation. Real pinned and free tube lengths belong to the connection study. The 5.05 m horizontal sway span to a wall return is measured as 6.00 − 0.65 − 0.30 m.

## How to run

Use the project Python environment, from the repository root. Assertions must remain enabled.

```powershell
$frame = '../outputs/Beam800x1050_Storey4000/Frame'
python -B "$frame/test_frame.py"
python -B "$frame/run.py" --m0 --inputs
python -B "$frame/run.py" --inputs
python -B "$frame/test_frame.py" --integration
python -B "$frame/run.py" --m0
python -B "$frame/run.py"
```

The default section test needs no model. The integration test uses the current geometry and synthetic actions to exercise routing and independent verification. The optional staging fixture tests rejection of the old geometry and reshapes connectivity in memory before the four new models exist. Neither test provides design results.

The input check verifies geometry, mass assignments, receiver and stud schedules, configuration and model hashes. A design requires 49 matching solution folders per case. It adds 16 signed isolated-frame actions, including second order, for 25% of the governing directional shear, then reuses those actions for each branch. No full-building run is launched by the frame scripts.

Sources.csv reports the isolated frame force imbalance in kN. For this numerical equilibrium check only, divide the largest absolute imbalance by the smaller target base shear to bound both axes. Require at most 10⁻¹⁰ relative and 10⁻⁶ kN absolute. The former 10⁻⁷ kN test remains visible in old_absolute_check. M0 returned 1.00842 × 10⁻⁷ kN, equivalent to less than 0.000101 N. This threshold change affects numerical acceptance only. It changes neither member demands nor strength limits.

Base/Direct reselects for M0. The Common branch combines M0, M1, M3 and M5 into a location-specific schedule across the layouts. Each variant reselects all bars independently and retains 1.05 times beam bending and shear, 1.4 capacity shear based on provided end strength, 415 MPa maximum shear-steel credit and the 4 MPa section shear screen.

| Branch | Adjacent earthquake action | Unbalanced apex pull |
|---|---|---|
| Direct | Ordinary signed actions and spectrum envelopes | Excluded |
| DirectPull | Same | Included |
| AnnexB | 2.75 on adjacent seismic axial and bending components of ULS ESM and MRSM | Included |
| YieldCap | Research sensitivity limiting overstrength by the computed level brace demand | Included |

The peak and support-specific shear checks use a residual brace fraction of 0.30 in the pull branches. In CriticalDepth.csv, SUPPORT uses each brace lever arm, while BOTH_MAX applies the larger reaction at both ends. The middle retains the larger value. A flagged diagnostic selection is a hold. No output releases the P36 wall connection. WallEnds.csv identifies all 250 affected beam ends, divided into top and bottom faces. Projected crossings omit three-dimensional hook, splice, anchor and connector interference.

## Detailing basis

[NBC 105:2025, Seismic Design of Buildings in Nepal](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) governs the following screens.

- Annex A §§4.1.2–4.1.3 and Figs. 4-3 to 4-5 cover beam longitudinal and transverse reinforcement. BeamLinks.csv records first-link and pitch targets. For the 1,050 mm beam the end detailing zone uses a conservative 2,100 mm extent. Segment zone tags represent the analysis mesh.
- Annex A §§4.2.2–4.2.3, Fig. 4-7 and Eqs. 4.2.3.1–2 give the column reinforcement limits and use the 4,000 mm storey height for equilibrium shear. The verifier rebuilds this shear from the joint beam strengths. The steel limit is 4%.
- Annex A §4.3, Eqs. 4.3.1 and 4.3.3, uses 2,950 mm clear length and gives 1,300 mm confinement from each joint face. ColumnConfinement.csv reports actual mixed bar areas, link area and pitch checks. The selected column ties continue through the middle zone. This schedule does not calibrate a nonlinear confined-concrete material.
- Annex A §4.4 covers joint shear and the column-to-beam strength comparison. The existing method waives the latter at 36 roof directions. The steel-frame Annex B §6.2, Eqs. 6.2.1–2, supplies the separate uncapped adjacency comparison. Its applicability to the hybrid system needs review.
- IS 456:2000 §§38–41 and Tables 19–20 supply the project section and torsion checks. The script retains the project's linear biaxial extrapolation in tension. A separate axial tension interaction review remains necessary.

Results represent fixed-force frame design. Connection stiffness, bearing, plate restraint and changed member mass or stiffness require separate verification before nonlinear histories. A successful script exit indicates completed checks only.

## Independent schedule and force audit

Use `python -B "$frame/audit.py" --m0` for the base schedule or `python -B "$frame/audit.py"` for all four common schedules after design. The scripts write Audit.csv, and where applicable TensionBounds.csv, PullSensitivity.csv and PullBounds.csv. Model identifiers, case counts, isolated-frame hashes, section dimensions, shear stress and failure counts are rechecked without starting a new analysis.

TensionBounds.csv reports the governing N, My and Mz for columns governed by tension. For symmetric steel at the 4% limit, the project's uniform tensile stress of 0.87 × 550 MPa gives 32,346.6 kN at zero moment. Releasing steel tension or adding concrete compression can create at most 0.65 m of moment arm per kN about either centroidal axis. The one-axis upper bound is (32,346.6 − tension in kN) × 0.65 kNm. A demand exceeding it cannot be resolved by rearranging a symmetric cage within 4%. The linear biaxial comparison uses the project's tension extrapolation and is a separate screen. Being below either upper bound cannot certify an actual cage.

[ANSI/AISC 341-22 §F2.3(b), Seismic Provisions for Structural Steel Buildings](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=123) uses expected strengths in its SCBF post-buckling analysis. The permitted post-buckling compression is at most 30% of expected compressive resistance. The project baseline instead uses 30% of nominal tension as residual compression. The direct RC apex reaction screen uses (tension − residual compression) × 4/5, with the physical workpoint slope. The 1.10 and 1.25 tension multipliers are test values. Equal expected compression and tension before buckling gives an optimistic minimum unbalance for those multipliers. Zero residual cases remove compression credit. For the receiver comparison the two limits from Ends/Bearing.csv are 1.375 and 1.25 times nominal tension. The receiver_30 sensitivity credits 30% of that compression limit. Neither receiver case is a specified material Ry. Actual joint behaviour, receiver stiffness and redistribution are outside these fixed-action calculations.

The reports preserve moment and shear from the selected bars, add simple gravity shear at the apex, and compare the section's 4 MPa ceiling and the three-hinge mechanism. The 1,005 mm value is an optimistic effective-depth ceiling assuming 25 mm cover, a 10 mm link and a 20 mm longitudinal bar. The local routing menu actually requires at least 37 mm plus half a bar diameter. Increasing link steel cannot recover an exceeded stress ceiling. A larger pull requires fresh link, section and host design. Where a steel receiver redirects force into columns or walls, these direct RC apex screens are alternative load paths. Their forces must not be added a second time to the same receiver. Receiver penetrations interrupt the assumed continuous tie schedule and require their own confinement check.


## Steel bypass comparison

Run `python -B "$frame/apex.py"` after the input checks. ApexGeometry.csv joins 188 current legs by 94 apex pairs, 56 distinct locations, against the receiver force levels. ApexGeometrySummary.csv compares the support reaction with zero allowance for simple gravity, sway shear and torque. A 2.35 m half-span applies at each column. Wall-line and wall-face alternatives use 3.00 and 2.70 m to the wall-side support. These alternatives describe the same spans. Do not sum the two wall counts.

The lower-bound effective depth is (larger reaction × 1.05) / 3.2 mm. The table also gives the corresponding value without 1.05, a fixed-force minimum width, and a lower estimate of the fraction of the vertical imbalance to be diverted into a dedicated steel path at d = 989 mm (one 40 mm bar layer and 41 mm to its outside). All three are idealised reaction screens within the existing simply supported apex assumption, without load redistribution. They do not predict the exact reaction of a rigidly connected frame. Any new beam or receiver requires fresh gravity, modal and earthquake analyses.

## Interpreting dimensional bounds

For each shear envelope ShearBounds.csv retains the 25 highest-use zones and every zone above 4 MPa. The width calculation updates the torsion term for the changed width. The depth comparison holds bar offsets fixed. Both keep the existing reactions, provided end moments and selected bars fixed. TensionBounds.csv also solves for the smallest square side that could satisfy each idealised bound with 4% steel and a full half-side lever arm. This best-case lower bound does not provide a usable section. Real clear cover, material compatibility and biaxial response reduce the available resistance. A dimension change must be checked on a rebuilt model.

## Eight wall corners and common links

The original 800 × 1,000 mm common schedule used a 65 mm inward shift where two sets of 40 mm bars crossed. At 4 m floor to floor with 1,050 mm beams, the same 65 mm shift leaves 924 mm effective depth at the affected wall end. The larger reaction at both ends still fails at the eight previous ends. The support-specific reaction passes. The two comparisons are retained separately.

After completing the common schedules, run the following commands to check the eight corners. The first command requires the archived Mesh105_yield_offset files for historical comparison only. All new schedule selections use current case forces.

```powershell
python -B "$frame/reconcile.py"
python -B "$frame/corner.py"
python -B "$frame/envelope.py"
```

- Common/EightZones.csv pins the old and new checks to the same beam, end, support nodes and floor. The split first substitutes the new bar depth at the old equivalent shear and then substitutes the new equivalent shear.
- Corner25 changes the crossing order at four wall corners on each of floors 13 and 25. Each affected end has an outer Ø25 layer, an orthogonal layer 50 mm inward, and where needed a second Ø25 layer 130 mm behind the first. This preserves a projected 25 mm clear gap. On floor 13 X is outer. On floor 25 Y is outer. Both braced beam directions are rechecked.
- For **both reaction envelopes**, use **CornerEnvelope.csv** for the 16 affected ends and **EnvelopeLinks.csv** for all 1,786 beam zones in the chosen branch. These supersede the local-only links in CornerDetails.csv, BeamLinks.csv and Beams.csv. LinkSummary.csv checks both potential tension faces and both shear assumptions. Each branch requires 20 link upgrades including all 16 wall ends.
- In the YieldCap branch the floor 13 X face uses 14 + 4 Ø25 top and 14 + 3 Ø25 bottom. Its orthogonal Y face has 9 Ø40 each side. On floor 25 Y has 7 Ø25 top and 6 Ø25 bottom. X has 3 Ø40 top and 2 Ø40 bottom. The 16 ends have four-leg Ø16 links at 100 mm for the two envelopes. These are projected arrangements. With nine 40 mm bars, the clear gap over the 718 mm width is only 44.75 mm. Pipe sleeves, crossing links, bends, concrete placement and connection hardware remain separate three-dimensional checks.
- The nominal rear-brace assumption passes the corner reaction screens with these details. The 1.10 multiplier already causes 52 local and 72 upper-reaction stress exceedances on the 168 apex zones in Corner25/YieldCap/PullBounds.csv, and all 56 distinct mechanisms exceed unity. The uncapped Annex B branch has independent column and beam failures. Neither corner schedule authorises nonlinear response-history analysis.

The 4 m study has four isolated-frame absolute imbalances between 1.008 × 10⁻⁷ and 1.083 × 10⁻⁷ kN. Their largest normalized upper bound is 1.383 × 10⁻¹¹. The original absolute check remains visible in each row.
