# U800 · Adopted M0–M6 research design

[Dashboard](index.html) · [Excel](../../../REPORTS/STUDIES/P36_U800_ROOF/ALL_LAYOUTS/UNIFORM/20261227_U800_ROOF/Roof800.xlsx) · [Word](../../../REPORTS/STUDIES/P36_U800_ROOF/ALL_LAYOUTS/UNIFORM/20261227_U800_ROOF/Roof800.docx) · [PDF](../../../REPORTS/STUDIES/P36_U800_ROOF/ALL_LAYOUTS/UNIFORM/20261227_U800_ROOF/Roof800.pdf)

**Use this baseline for comparison. Hold nonlinear records and construction release.** M45, Fe550 design steel, uniform 800 × 1,000 beams and 1,300 square columns, 600 × 1,500 coupling beams, 140 mm ShellDKGQ slabs with rigid in-plane diaphragms, 600 mm wall with a centred 36 mm plate and 406.4 × 20 CHS without ribs. The 25 floors and openings are fixed. M0–M6 have 0/20/0/56/36/112/72 active CHS and 0/0/20/0/20/0/40 damper legs. [Model hashes](Build/Weights.csv) identify each assembly. The retained parent metadata keys that contain “trial” preserve provenance. Fe550 applies to the resistance checks, not to a released nonlinear material card.

## Load assignments and support reactions

The owner specified an accessible level 25 at 1.5 kN/m². Each floor has 480 m² on 14 source areas. [Assignments](Build/Assignments.csv) cover 175 levels across the alternatives. [Actual factors](Build/AppliedFactors.csv) were read back from 343 action files. [Self-weight](Build/Components.csv) and [reaction balance](Build/Paths.csv) are independently recomputed from the source and assembled objects by [assignments.py](Build/assignments.py).

| Unfactored vertical load | Each level 1–24, kN | Level 25, kN | Per tower, kN |
|---|---:|---:|---:|
| Wall lines, 18 × 6 m at 7 kN/m and 12 × 6 m at 4 kN/m | 1,044 | 1,044 | 26,100 |
| Partition at 1.5 kPa | 720 | 720 | 18,000 |
| Floor finish at 1.5 kPa | 720 | 720 | 18,000 |
| Ordinary live at 4 kPa | 1,920 | 0 | 46,080 |
| Accessible roof live at 1.5 kPa | 0 | 720 | 720 |

- All 26,451 object-pattern pairs reconcile. The roof replaces ordinary live on 14 panels per tower. 1D + 1L decreases 1,200 kN and active seismic weight decreases 576 kN. The gravity check uses 1.2D + 1.5L, including 1,080 kN factored roof live. Capacity shear uses D + 0.5L. The project takes D + 0.3 ordinary live in earthquake combinations and 0.9D in stability cases. The roof exclusion from earthquake combinations is the project decision. Table 5-1 addresses seismic weight.
- All 42 individual reactions reconcile within 0.000001 kN. The original console divided each pattern by all 25 floors. The revised mean includes only assigned panel areas. This corrected the displayed intensities without changing forces. The source has 76 fixed entries. 32 physical supports take elastic reactions. The horizontal mass follows source restraints and includes 219.623 kN at 21 other mesh points at the base. The original solver logs record the earlier display. The seven load-path calculations were rerun after the correction.
- Self-weight uses 3,687.5 m of beam clear length, full column segments and full slab plan area. On 3,230 m² of plated shell the weight per m² is 0.564 × 24.992618 + 0.036 × 7.85 × 9.81 = 16.86814 kN. The net increment is 6,048.41 kN. The coupling beams are unplated. The source uses wall area records for coupling self-weight and explicit TBI beam elements for response. The assignment comparison does not establish solid intersection ownership, independent native model equivalence or architectural intent. Check whether actual walls are also covered by the distributed partition allowance, especially on the roof.
- The damped layouts retain a host weight reserve while omitting the host stiffness. Proposed receiver hardware, bars as discrete mass, friction, anchor slip and damper qualification are outside the adopted elastic models. The [M5 receiver option](Ends/Weight.csv) could add 25,905 kN including allowances. Recompute demand with the selected hardware before proceeding.

## Decision by check

1. [91 completed stages](Build/Jobs.csv), [periods and P–Delta](Build/Periods.csv), [84 spectra](Build/Spectrum.csv), [3,360 mode contributions](Build/Modal.csv). The interrupted first attempts ran out of disk. The affected stages were repeated. The signed support forces are summed before CQC. Maximum corrected discrepancy is 0.000001124%. ULS ESM is comparative for this height. M2 governs spectrum drift at 0.69419% ULS and 0.13522% SLS.
2. [Frame schedule](Frame/README.md) across 1,786 beam zones, 450 columns and 900 joint directions has no programmed strength flags. All 1,800 projected column faces meet the local 25 mm target. The separate orthogonal check has 64 gaps below 25 mm and 24 wall-corner overlaps. D uses 44Ø40 + 12Ø36, with individual coordinates. Member-specific anchorage, transitions and actual hoop layouts remain open.
3. [Slabs](Build/Panels.csv) peak at 0.999139. [Pier sizing](Build/PierSizing.csv) peaks at 0.999891 on layout-specific bars, conditional on composite action. The 700 short-pier geometry exceptions and 80 IS comparisons stay separate. [Braces](Build/Braces.csv) reach 0.81099 at assumed shorter length and 0.85549 at workpoint length. The [receiver](Ends/README.md) has 28 adverse capacity-plus-gravity bearing exceedances at the 30 MPa sensitivity. Annex B is assessed separately.
4. [Plate and coupling schedules](Plate/README.md) cover 700 headers, 76 confined jambs and 200 opening edges. The area checks pass. Hook closures still collide. The full expected-steel transfer probe reaches 3.499 locally despite a 0.546 collective index. Verify the lesser expected wall strength, local stiffness, stability, cyclic connectors, steel boundaries and edge development.
5. Keep the eight bidirectional peak tests and full Northridge NLTHA on hold. Map the mixed Fe550 bars and separated layers into verified fibres and hinges before releasing any nonlinear setup. Physical FVD qualification remains outstanding. No raft design is included.

## Reproduction and review

Run `python -B verify.py` in this directory for the saved registers. The [geometry manifest](Views/U800/Manifest.csv) verifies matching IFC, Tcl and Python Studio projects in the offline download. The [viewer](Views/U800/README.md) is built from their tags and the current schedules. These exports are review copies. No native Revit test was performed.

Rebuilding requires the private parent U800 exports named in the [parent manifest](../20261227_UNIFORM800/Views/U800/Manifest.csv), project Conda environment and saved inputs. Keep a new output directory separate from existing models. Copy the scripts beside the new U800 directory and run from the repository root. Set the two path variables before running.

~~~powershell
$py = 'D:/condaenvs/etabs_env312/python.exe'
& $py -B "$out/Build/build.py" $parent "$out/U800" M0 M1 M2 M3 M4 M5 M6
& $py -B "$out/Build/gravity.py" "$out/U800" "$out/Build"
foreach ($n in 0..6) {
    & $py -B -m components.model.run_all_checks "$out/U800/M$n" --stages GRAVITY IS_INITIAL COMBINATIONS RAYLEIGH DRIFT MODAL MRSM --states ULS SLS --workers 2 --no-compression
    if ($LASTEXITCODE) { throw "Check M$n" }
}
& $py -B "$out/Build/ledger.py" "$out/U800" "$out/Build/U800Gravity.csv" "$out/Build"
& $py -B "$out/Build/spectrum.py" "$out/Build" "$out/U800"
foreach ($step in 'assignments','factors','member_check') {
    & $py -B "$out/Build/$step.py" "$out/U800" "$out/Build"
    if ($LASTEXITCODE) { throw "Check $step" }
}
~~~

Use the Frame, Plate and Ends instructions for the resistance checks. Preserve source hashes and run the geometry export in an empty destination. Use the bundled document runtime to run report.py and the spreadsheet runtime for Book/build.py with the matching node_modules. The former 550, 700 and prior 800 results remain archival.

## References

- [Nepal NBC 105:2025, Seismic Design of Buildings in Nepal](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=53), §§3.6 and 5.1–5.2, Table 5-1. [Annex A](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=81), §§2.1–2.2, 4.2.2, 4.4.3, Table 4.3, §§5.5–5.6. Require certified Fe550 ductility and independently verify development. The 4% column limit governs.
- [AISC 341-22, Seismic Provisions for Structural Steel Buildings](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178), §§H6.3–H6.6, Eq. H6-1 and Commentary Fig. C-H6.2. Two-sided reinforced encasement is permitted. Centring and full bond are model choices. The documents do not certify this particular wall.
