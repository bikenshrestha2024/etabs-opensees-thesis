# Independent moment-frame strength at 25% base shear

[Size480 comparison and governing members](../../../REPORTS/STUDIES/Size480_Frame25/README.md)

## Reproduce the check

Select the Size480 study in **Saved layouts → M0–M6 ESM / MRSM → 25% independent frame**. In either Studio open the linked project with the matching `.cmd` companion. Choose **Direct OpenSeesPy → 25% independent frame**. Restart previously open interfaces to pick up the code. The command runs all seven layouts even when opened from one model. A plain project opened outside the linked launcher does not load the thesis dock.

```powershell
& D:/condaenvs/etabs_env312/python.exe -m components.nbc105.frame_quarter "D:/Thesis Opensees/Size480" --open
```

Keep the seven local exports, their signed ULS static records, ULS spectra, matched reinforcement schedules and the latest **Compare M0–M6** review together. After changes, regenerate these records before checking. The worker verifies case identity and consumes the latest saved design matching each model. Each run writes a new `REPORTS/Frame25/<timestamp>` folder in the study. An EXCEEDS report is a completed analysis with strength flags. No sizes, bar schedules, load cases or Studio models are changed.

## Basis and limits

Nepal Department of Urban Development and Building Construction, [NBC 105:2025, Seismic Design of Buildings in Nepal](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=24), §1.3, printed p. 3, specifies an independent moment frame minimum for dual systems. The following frame idealisation and loading procedure are engineering choices. The definition alone does not prescribe this exact submodel.

1. For each axis take 0.25 times the maximum of the intact ULS ESM base shear and the three intact scaled MRSM shears (central and both shifted cases). Require at least 90% modal mass participation and check §7.5 force scaling against the ESM minimum (p. 41). No displacement scaling. Full-building MRSM remains the primary dynamic analysis.
2. Distribute the reference force with §6.3 (p. 39) using the intact building weights and period. Apply §5.6 (p. 37) accidental torsion at ±5% of transverse width. Four independent static solves per layout cover X and Y with both eccentricities. Reverse signs by linearity. No quartering of intact member forces or inference of capacity from the sum of reactions.
3. Use an isolated first-order OpenSeesPy domain, actual frame axes, 25 rigid diaphragms, 18 column bases from the 32 physical foundations, 450 columns and 500 column-to-column spans. The intact model retains its 32 supports. Exclude the 250 wall-ending spans, walls, coupling beams, braces, dampers and slab flexure from lateral resistance. Assume centreline joints, fixed bases, and compatibility torsion for retained beams. Use Table 3-1 and §3.4 (p. 19), beam and column EI factors of 0.35 and 0.70, beam GJ factor of 0.10. Check six-component equilibrium. No independent P–Delta or nonlinear solve.
4. Keep the stored §3.6 gravity-only ULS combination and recover concurrent gravity actions by averaging opposite signed intact ESM records for each pair. Add and subtract the new frame actions with consistent signs at both cuts. This preserves the gravity load path with the walls present. Applying gravity directly to a stripped model would redistribute loads. No Annex B §6.2 amplification is applied.
5. Use the existing RC section functions and saved reinforcement for column P–My–Mz, column shear (no axial compression credit), beam axial force and equivalent bending including torsion at support faces and zone cuts, and shear with torsion against saved links. See [RC section equations](rc_section_design.py.md) and [design conventions](reinforcement_design.py.md) for NBC Annex A and supplementary IS 456 checks. Ratios above one flag exceedances. X and Y peaks include the corresponding concurrent gravity part. Gravity-only ratios are listed separately. Counts group zones by physical object and member family.

The result tests saved reinforcement under these assumptions. It does not determine collapse strength or prove all possible designs with the same section sizes fail. Review joint locations, effective spans, stiffness and torsion assumptions, secondary moments, capacity design, anchorage, collectors and detailing before accepting the dual-system classification.

## Size480 reinforcement proposal

Use **Size480 beam redesign** in either linked Studio dock or the main M0-M6 linear window. The [combined verification](../nbc105/size480_beams.py.md) adds signed second-order frame cases and checks a proposed schedule. **25% independent frame** continues to check the original saved cages. Both run in separate processes.
