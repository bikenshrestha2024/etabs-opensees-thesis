# M2 member checks for the common Trial 1 frame

[Source](../../../../validation/20261230_FVD_T1/members.py) · [Study](../../../../validation/20261230_FVD_T1/README.md)

This offline check reads the finished M2 Loma Prieta XY ULS interval. It uses an immutable receipt for 4.355 to 9.855 s. The transient input includes a 0.0025 s nominal step and a displacement tolerance of 1e-7. The run includes 48 subdivisions, 2,248 accepted steps and the initial state. No step used a relaxed tolerance. Analysis starts and queue controls are outside this module.

Run from the repository root with Python 3.12, assertions enabled. Use a new destination outside the study. The utility needs the local materials, model, original input records, Study 42 channel inventory, Study 45 signed cut routines, original T1 linear reference and corrected M2 linear results. The public summaries alone cannot reproduce the histories.

```powershell
python -B -X utf8 docs/validation/20261230_FVD_T1/members.py ../outputs ../outputs/FVD_T1/SeparateMemberReplay
```

## Identity and coverage

The finished receipt binds the run identity, completion, frame history and signed-cut history. The common bar receipt binds the installed Fe550 sections, geometry and reinforcement. The wall boundary and coupling cards can have different serialization in the run. Verify each digest against its own receipt and also require equality after JSON decoding. The installed 20 devices replace every M2 steel host. Any unexpected retained brace, changed source, missing member tag or inconsistent time array causes verification to stop. The numerical model assumes shared wall motion, full bond, rigid nodal transfer and ideal devices.

The study uses 1,300 mm square columns, 56 receivers of 950 × 1,150 mm, typical beams of 650 × 1,050 mm and the other beam zones in the common schedule. The 600 mm wall has 55 mm plate through storey 5, then 36 mm. Only 545 or 564 mm of concrete remains. The 100 coupling beams are 600 × 1,500 mm with a 2 m opening. There are 450 column, 3,300 beam and 3,200 wall elements.

## Tables and interpretation

- **MemberChecks.csv** gives the highest ratio and count above unity for each check. Count units differ by row. A row can represent frame segments, wall panels, signed cuts, axis results or time samples. Never sum across rows to estimate unique failing members. Blank time means only an envelope is reported. Record time includes the 4.355 s offset.
- **LinearAudit.csv** compares the former ancestor lookup with the model-matched M2 file. The ancestor represents a different layout. All 1,778 beam uses, 450 column uses, 450 axial forces and 450 moment capacities change. All 29,340 original nonlinear check rows remain identical. The installed frame uses Fe550. The inherited linear design comparisons preserve their original material basis.
- **ColumnPMM.csv** retains both end peaks for all 450 columns. **ColumnFlags.csv** retains all five samples above unity. The existing [Review 49](../../../../validation/20261230_REVIEW49/Columns/pmm49.py) section routines use simultaneous compression and two bending moments at 276 member times. Axial histories reconcile to the accepted clock. Both terminal end vectors reconcile to the final frame actions. The ratios remain comparisons. Simultaneous moments are missing for the other 1,973 states.
- **ColumnSensitivity.csv** evaluates members 193 and 199 at the same 276 sampled states and both ends. The 20-bar case uses the installed section. The 24-bar option adds one 36 mm bar at each face midpoint, 576 mm from the centroid. The 28-bar option uses the project cage with eight additional bars. Both alternatives retain the original concrete size and Fe550. Neither alternative changes the model, updates frame demands or verifies the tie layout.

The [publisher's member checks](../../../../validation/20261230_OUTRIGGER_BEAMS/nonlinear_publish.py) use the model-matched bar pack. Native concrete strain envelopes replace the compression proxies as deciding core screens. Bar yield, cover loss, coupling diagonal and yield forces, column axial demand, uncapped torque and combined plate interaction are comparison values. The sampled beam shear and torsion check uses simultaneous forces at the available 276 times. Joint response, missing end histories and independent device sign confirmation remain open.

[Review 49](../../../../validation/20261230_REVIEW49/Compare/compare49.py) provides the accepted-step signed wall checks. The 375 cuts use every accepted state. Plate interaction is 1.343425 at record time 8.445 s compared with 1.342414 from the sampled histories. The matching steel shear and whole-pier ratios are independent screens. Retain both resolutions as different checks. Passing the available force and travel screens does not clear the whole structure or the plate interaction.

## Completed interval update

The closed interval reader also calls the private PMM and summary helpers. Explicit start times and sample counts allow the Gorkha clock. Only the original M2 path creates its special cage comparisons and four M2 coverage notes. Default use and the published FVD_T1 evidence remain unchanged.
