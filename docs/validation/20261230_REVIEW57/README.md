# Trial 3 critical earthquake runs and Review 57

The [Trial 3 Word and Excel schedule](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_SIZES) at commit bf7d816a9 is the input to this seven-window numerical investigation. The user subsequently authorized these checks. The earlier P36, large-beam L5R40 and common T1 dispatchers remain independent and held. The existing linear-model metadata is preserved. Authorization for a numerical run makes no change to design approval.

[Word note](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_57/Depth650_Review_57.docx) · [Excel comparisons](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_57/Depth650_Review_57.xlsx) · [Tables](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_57) · [Coordination with Claude](https://github.com/bikenshrestha2024/etabs-opensees-thesis/issues/75)

## Critical windows

The ranking uses the largest numerical member check on the 48 comparable completed P36 building windows. Nine other completed windows corroborate the choices when included separately. The 133 rows of Critical57 retain untested combinations and the distinction between numerical checks, flags and missing data. Interrupted and stiffness sensitivity runs do not qualify for the primary ranking. Reduced damper models and full records are separate evidence. A different motion can govern under T3 or for another measure.

| Dispatch | Layout | Event, part 1, XY | Elapsed record time (s) | Earlier governing screen | Steel braces | FVDs |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | M2 | Kocaeli | 2.125–9.625 | Damper | 0 | 20 |
| 2 | M4 | Loma Prieta | 4.355–9.855 | Beam | 36 | 20 |
| 3 | M6 | Gorkha | 41.785–49.285 | Wall pier | 72 | 40 |
| 4 | M5 | Gorkha | 41.785–49.285 | Wall pier | 112 | 0 |
| 5 | M0 | Loma Prieta | 4.355–9.855 | Beam | 0 | 0 |
| 6 | M1 | Gorkha | 41.785–49.285 | Wall pier | 20 | 0 |
| 7 | M3 | Gorkha | 41.785–49.285 | Wall pier | 56 | 0 |

Each window starts from its own gravity equilibrium. Mixing motions across layouts is useful for finding problems but does not measure relative damper effectiveness at equal excitation. Gorkha XY had the largest mean numerical check in the six complete prior comparison groups. These short windows cannot establish full-record or code-suite performance.

## What the models use

The 750 main beams comprise 342 at 650 × 1,050, 330 at 650 × 950 on storeys 14–24, and 78 at 950 × 1,150 on storeys 12, 13 and 25. All 450 columns are 1,300 square. All sizes are in mm. Concrete is M45 with a 36 MPa unconfined cylinder input. The grade limit remains M50. Fe550 is assigned to the reinforcement. T3 retains the 600 gross wall, two curtains, 55 mm embedded plates on storeys 1–5 and 36 mm above, 600 × 1,500 diagonal RC headers, and CHS 406.4 × 20 where installed. Both damper levels use the same Maxwell parameters. Each [ViscousDamper](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) has Cd 5,200 kN·(s/m)^0.4, exponent 0.4 and K 362,478.46 kN/m. It replaces its own brace leg.

The [column audit](README_column.md) distinguishes the confined peak from plain strength and from the interaction surface at a specified strain. The 0.75281 peak-strength ratio and 1.02313 fixed-strain result come from different criteria and records. A design-factor exceedance remains a separate finding. The 238 premature cutoffs belong to the earlier R56 alternative. T3 has none. For new designed frames, the material check rejects an invalid [Concrete04](https://openseespydoc.readthedocs.io/en/latest/src/Concrete04.html) peak/cutoff order. Optional internal tie diameters affect actual transverse area. The R57 layout with smaller internal ties repairs the sequence in the alternative. It has not been assigned to T3. The original designed-reinforcement input for Review 56 is preserved byte-for-byte with its historical digest in that review's inputs directory.

Each isolated T3 worker loads the pinned engine and T3 bar pack. The command check validates reinforcement on 3,750 frame pieces, 3,200 plated panels, 225 piers and 100 coupling hinges, with 96-mode CQC demand and at least 90% effective mass in each horizontal direction. All 225 piers have their own end cages. The adapter expects zero extra end cages, replacing the earlier T1 count of 132. The 172 unique frame sections expand to 181 frame declarations with torsion variants. Six confined wall end cards and two web cards are separate. Nonlinear materials can respond elastically below yield.

The analysis uses 32 physical supports, gravity first, the source-distributed mass, 2.5% inherent damping, a 0.0025 s requested step, 1e-7 m tolerance and no relaxed tolerance. The inherited 1e-5 beam axial stiffness factor remains a modeling limitation. Outputs include frame and hinge histories, nonlinear braces, wall and J2 plate response, FVDs where installed, energy, base shear and roof movement. The signed recorder covers 375 pier cuts with 24 actions at each accepted step. Kinematic compatibility of shared layers models perfect bond. Connections and interface slip are outside this validation.

## What is still open

The 30% residual compression comparison reproduces the released elastic schedule. M6 cap beam 608 start-zone hoops reach 0.999933. The separate zero-residual search also changes adjacent forces. Its flagged zones do not count distinct installed failures. T3_Elastic57 and T3_Zero57 keep these checks separate.

The [wall check](README_wall.md) reproduces 1.93517 with the earlier thick-plate M50 assumption. For T3 thicknesses the earlier RC share gives 1.64685. The [diagonal check](README_diagonal.md) reaches 1.47421 using saved forces from earlier buildings. The T3 elastic maximum is 0.94295. The new histories are required to distinguish these screens from actual T3 demands.

A separate calculation for a steel link within 1,920 mm replaces the previous protected transfer estimate of 1.19620 with 0.98749, or 0.85006 at the saved loads. This uses a 150 mm jamb and 440 MPa yield at that thickness from the [Dillinger material table, p. 2](https://en.dillinger.de/app/uploads/2024/03/20161026105700-DILLIMAX_500_09_2016_E.pdf#page=2). Thinner plates in that sensitivity use 335 MPa. The protected link force is 8,880.3 kN. Retaining the historical RC shear with that detail gives 1.99452 at M45. This conditional transfer result leaves the shear mechanism open. Neither the 150 mm plate nor a steel coupling link is in this batch.

## Operation and reproduction

Open **Live NLTHA trials.cmd** from Downloads. Closing the monitor leaves the hidden controller and workers running. **Hibernate PC** requires confirmation and suspends the whole machine. After wake check the elapsed times. Shutdown and reboot do not preserve live solver state. No automatic Windows power policy was changed. New starts are staggered by at least 240 seconds and require 5 GiB free RAM, 7 GiB free commit and 25 GiB free disk. At most four workers run together. A T3-only PAUSE_STARTS file blocks further starts. Two consecutive worker failures also hold new starts. There is no automatic rerun of an existing output directory.

Local root is `outputs/OutriggerBeams/T3/Critical`. A job such as `OutriggerBeamsT3_M2_Kocaeli_XY_ULS_1` names study, layout, event, axes, state and part. Prepared records bind the model, settings, motion, bars and solver. Queue.json shows current status. Logs and Runs are per job. A Finished.json receipt requires the completion, finite channel, tolerance, energy, recorder and signed-cut checks. The controller then requests local member tables and Office reports under Reports. Completion does not grant a member pass. The 19 source tables in the review workbook describe prior evidence and selection. The four T3 input and comparison CSVs are separate. Use [T3_Inputs57](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_57/T3_Inputs57.csv) for the prepared model identities. Live checkpoints and incomplete runs are excluded from the published results.

To verify the archived review, run `python -B docs/validation/20261230_REVIEW57/verify57.py` from the repository in etabs_env312. To recheck local prepared identities, run `audit57.py` with the outputs and report directories. The commands below document staging on a fresh matching local workspace with the original T3 models and paired motions. They do not dispatch histories. Use the existing queue on the analysis machine.

```powershell
$tools = 'docs/validation/20261230_OUTRIGGER_BEAMS'
$review = 'docs/validation/20261230_REVIEW57'
$dest = '../outputs/Study57/Review'
$env:PYTHONPATH = (Get-Location).Path
python -B "$tools/check_trials.py" ../outputs ../outputs/Study57/Linear T3_M2 T3_M4 T3_M6 T3_M5 T3_M0 T3_M1 T3_M3 --tables ../outputs/OutriggerBeams/T3/Tables
python -B "$tools/nonlinear_demand.py" ../outputs/OutriggerBeams/T3 M2 M4 M6 M5 M0 M1 M3
python -B "$review/critical57.py" $dest
python -B "$review/batch57.py" ../outputs --stage "$dest/Critical57.csv"
foreach ($m in 'M2','M4','M6','M5','M0','M1','M3') {
    python -B ../outputs/OutriggerBeams/T3/Critical/nonlinear_queue.py --check $m
}
python -B "$review/audit57.py" ../outputs $dest
```

The [launch snapshot](Launch.json) records the dispatch state when the evidence was archived. For a fresh copy of the controller, the explicit run switch is --run and the process belongs in a hidden Windows session with an absolute path to the staged nonlinear_queue.py. Closing the monitor is safe. User-requested hibernation uses Windows [shutdown /h](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/shutdown) with confirmation.

The corresponding OpenSeesPy and Tcl Studio exports and Revit IFC files are linked by model and configuration hashes in Exchange57. They represent geometry and reference assignments. Run inputs are the authoritative source for nonlinear laws. The IFC checks do not establish native Revit edits or a fabrication model.
