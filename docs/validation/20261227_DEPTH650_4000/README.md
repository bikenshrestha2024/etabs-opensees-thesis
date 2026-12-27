# Damped outriggers at two 3.80 m storeys

[Open the floor plan](index.html) · [Workbook](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/20261227_DEPTH650_4000/Depth650.xlsx) · [Word report](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/20261227_DEPTH650_4000/Depth650.docx) · [PDF](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/20261227_DEPTH650_4000/Depth650.pdf) · [Response table](Build/Comparison.csv)

**Research frame strength passed across M0–M6.** Use [Nominal/DirectPull](Frame/Nominal/DirectPull/README.md) with the [envelope hoop schedule](Frame/Nominal/DirectPull/EnvelopeLinks.csv). The [research basis](ResearchBasis.json) retains nominal inverted-V brace imbalance and direct RC actions. All 1,778 beam zones, 450 column storeys and 900 joint directions meet the selected checks. The beam mechanism ratio reaches 0.999904. The eight earlier crossing deficits clear, with at least 25 mm in the projected checks. Anchorage at 500 wall faces and three-dimensional detailing remain open.

**Thesis remark on the 2.75 factor.** For numerical research the extra amplification of adjacent RC seismic axial forces and moments is omitted. The separate [Annex B comparison](Frame/Detail/AnnexB/ByLayout.csv) keeps gravity unchanged and uses a separate reinforcement design. M1, M3 and M5 each flag 48 zones and four columns. Its common envelope has 56 flagged zones in 26 spans and four columns. The extra factor does not block research runs. [NBC 105:2025 Annex B §§1, 6.1–6.2, printed pp. 81, 93–94](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=117) includes inverted-V bracing. Applicability to the mixed RC and steel system needs confirmation. This assumption does not establish an exemption or design approval.

**Bidirectional Northridge startup.** [M0 and M2](Smoke/README.md) each completed 48 strict increments to 0.120 s of 39.96 s. These runs exercise the baseline and the damper-only layout. Neither contains a CHS brace. This is a numerical diagnostic. It does not verify peak performance or qualify the dampers.

## Standard quick checks

Use the [ranked input list](Build/QuickChecks.csv) from revision 8211ac5af. The 19 pieces cover eight pairs in both directions. Kobe XY and Hector Mine XY and YX each have a second piece. The Studio queue started on 27 December 2026. The [timestamped register](Build/QueueSnapshot.csv) separates solver state from evidence of a completed check. An empty demand cell means no verified result is available. The [first six ULS modal periods](Build/PeriodReuse.csv) are 1.00127 to 1.01838 times the Member4000 reference by mode number. This lies within the project screening range of 0.95 to 1.12. The range is a research convention. It does not guarantee that every nonlinear maximum is captured.

Use **Quick check M0–M6** for the standard intervals. Use the exact published starts and durations. The order starts with Loma Prieta XY. The two Northridge pieces are ranked 9 and 11. The 0.120 s historical diagnostics do not count. A short piece initialized at rest cannot reproduce the preceding damage history. Keep the full bidirectional Northridge record separate. The launch audit checks files and intervals. The installation audits below use additional records.

## Live queue and damper inputs

The [80 scheduled device legs](Build/LegsM2M4M6.csv) use Cd = 5,200 kN/(m/s)^0.4 per damper, α = 0.4, zero gap and series stiffness K = 362,478.46 kN/m. M2 and M4 each have 20 devices, M6 has 40. M0, M1, M3 and M5 have none. A blank global override in the plan instructs the runner to read the device data. See the [OpenSees Maxwell material model](https://opensees.berkeley.edu/wiki/index.php/ViscousDamper_Material). The coefficient is a numerical input. Product capacity, speed, stroke, energy and heat dissipation still need qualification.

The [installed design hashes](Build/InstalledDesigns.csv) cover all seven input sets. The [wall audit](WallAudit/README.md) checks the two short startup tests. The [Loma Prieta audit](LiveAudit/README.md) checks the actual M0 and M1 installations. P36 and concrete have compatible displacements. The 1,150 end panels and 2,050 web panels have different reinforcement assignments. The postprocessor uses the smaller scheduled effective depth across beam faces. Back-calculating depth from the enlarged common hoop envelope would combine different demands.

On the analysis workstation, run `python -B ../outputs/Depth650_4000/Build/quick_gui.py monitor` from the repository in the project Conda environment. This opens the existing queue. Do not start it again. With the window closed the independent job continues. The queue dispatches up to three workers and checks disk and memory before new work. The time column measures analysis seconds from the start of each piece.

Run `python -B ../outputs/Depth650_4000/Build/queue_audit.py 20261227_182601` to refresh the register locally. The read-only checks reconcile the job list and the source motions, start time, design hash and settings when available. For finished windows the script reads that run's own reinforcement, step, recorder, energy and member data. Repeated pieces are distinct. A failed solve, missing evidence or ratio above unity needs review. The member screen cannot release a full run by itself. No full record is included. NBC 105:2025 [§§9.3.1–9.3.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=68) remains the reference for nonlinear history analysis.

## Review without a new solve

Download and extract the compact results together. Open index.html in a browser. The plan contains all 25 floors and M0 through M6. Select a floor, model and beam to see width × depth, headroom, support, device contact and the shared shear flags. Enable the optional 2.75 comparison to see red dots for flagged spans in the common comparison. The per-layout flags appear in [ByLayout.csv](Frame/Detail/AnnexB/ByLayout.csv).

The main GUI and both Studios use the same Python solver runner. **Saved results** checks the active models against 28 comparison rows and opens the local page. **Run all checks** starts fresh jobs. Launching the same job through another entry point does not reduce storage.

On the analysis computer the full study lives under outputs/Depth650_4000. Use the shared Conda environment etabs_env312. Open.cmd with no argument opens the saved page. The commands below use the existing local Cases and Studios directories. Set THESIS_REPO to the checkout if needed. The compact download omits model binaries, ground motions, raw histories and external tools.

```bat
Open.cmd verify
Open.cmd gui
Open.cmd 3d
Open.cmd openseespy M5
Open.cmd tcl M5
```

The 14 Studio files are geometry reviews. [Studio receipts](Build/StudioViews.csv) identify their project, model and configuration digests. Each has 3,300 ordinary beam segments, 450 column segments, 200 line segments for 100 coupling beams and 3,400 refined wall panels per material layer. The wall mesh splits 200 source panels. Corresponding steel and concrete layers are separate. Solver constraints and nonlinear behaviour need independent verification.

## Common model

All seven layouts use 672 beams at 650 × 1,050 mm, 78 wider spans and 1,300 mm square columns. The 28 deeper spans have 1,150 mm overall depth. The 14 widest are 1,100 × 1,150 mm. The [schedule](Build/Locations.csv) gives all 750 sizes and the [level counts](Build/FloorWidths.csv) show the 18 deep spans at L12 and ten at L13. L24 has no extra widths. L25 has 28 wider spans. Width never exceeds depth. Levels 12–13 and 24–25 are 3.80 m apart. The remaining 23 storeys are 4.00 m high. The roof elevation is 99.60 m, the minimum frame clearance is 2.65 m and the minimum below a coupling beam is 2.30 m before finishes.

All layouts use M45 and Fe550, 600 mm walls with 282 mm of concrete on each side of the assumed 36 mm plate, explicit 600 × 1,500 mm coupling beams, 140 mm ShellDKGQ slabs and CHS 406.4 × 20 mm without ribs where present. [Layout counts](Build/TrussLocations.csv) distinguish the M0 control, M2 damper-only arrangement and combinations. The 3 m half-bay gives a 4.84149 m brace or device axis. Damper hosts carry a mass allowance only. The 5,200 coefficient, 0.4 exponent and 362,478 kN/m stiffness are proposed numerical inputs. Force, stroke, velocity, energy rating and testing remain open. The static comparisons give no credit for added device damping. Local receiver, anchor and stud weights are excluded.

## Results and interpretation

* [Gravity and mass](Build/Weights.csv), [load assignments](Build/Assignments.csv), [factors](Build/AppliedFactors.csv) and [paths](Build/Paths.csv) cover 91 stages, 343 combinations, 42 load paths and 84 spectrum cases. Gravity uses 4 kPa occupied live load, 1.5 kPa roof live load, 1.5 kPa each for finish and partition and the assigned 4 and 7 kN/m wall lines. Seismic weight includes 30% of occupied live load and excludes roof live load. Interrupted writes were isolated before retry. The delivered tables require matching model hashes and complete results.
* [Period and drift comparison](Build/Effects.csv) shows the combined geometry change against both 4 m references. Relative to the previous selective schedule, the first-mode periods shorten by 0.72–1.49% and ULS modal base shears rise by 0.43–1.04%. ULS modal drift changes range from −1.47% to +0.35% relative. The simultaneous beam changes prevent isolating the storey-height effect. See [NBC 105:2025 §§3.2, 5.5 and 7.5](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=38). ESM is a ULS comparator. Modal results govern the dynamic linear comparison. The governing corrected support and inertia CQC discrepancy is 0.00000182%.
* [Frame](Frame/README.md) and [branch comparison](Frame/BranchAudit.csv) separate direct actions, brace imbalance and amplified actions. The common direct frame peaks at 0.999757 for beams and 0.816798 for columns. The nominal imbalance strength check also clears. Applying the steel-frame Annex B §6.2 form to adjacent RC members is an additional research sensitivity. Confirm applicability separately. End steel affects capacity shear. At least 24 amplified zones require more effective depth than the entire section, even at the calculated lower bound. The shared detailed route clears projected crossings. It still needs 500 terminal anchorage checks. The four columns are 50, 70, 210 and 230 at L12. Larger-column comparisons keep the original actions and have no adoption status.
* [Wall, slab and brace checks](MemberChecks/README.md) include the 700 local short-pier exceptions with fixed openings and separate IS checks. Fifty free-edge panels per layout need long-term restraint verification. The [wall mesh study](Interface/README.md) and [nonlinear probes](Interface/FSAM.md) do not establish whole-building equivalence or qualify composite transfer. [AISC 341-22 §H6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178) requires additional evidence where that system is claimed.

## Reproduction

Run the build scripts from the repository root using the existing direct source inputs and the exact project environment. The archived U900_4000 and Selective650_4000 comparisons are references only. The schedule inputs are ScreenWidths.json and Depths.json. Build/solve.py checks the original digests and skips finished cases. Build/assignments.py, Build/review.py and Build/plan.py audit the published runs and generate the plan. Build/studios.py regenerates geometry projects. Full working data and local executable paths stay on the analysis machine. The condensed evidence supports inspection independently of these inputs.

## Reading and preserving results

The [Studio register](Build/QueueSnapshot.csv) and [timing snapshot](Build/Pace.json) are dated observations. The local monitor recalculates time remaining by summing the accepted seconds per elapsed second of the active runs and dividing the outstanding simulated duration by that rate. Startup, future retries, longer pauses and changes in shaking can affect the forecast. The full earthquake analyses are additional.

The [GitHub results release](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/tag/depth650-records-20261227) holds the compressed response data. The first two archives are **startup diagnostics only**. [M0](Build/Verified/startup_M0.json) and [M2](Build/Verified/startup_M2.json) each cover 0.12 s of Northridge XY, 48 increments and 49 recorded states. Neither counts toward the 133 windows. A ZIP contains the generated responses under `NONLINEAR_RC/XY` or `NONLINEAR_RC/YX` with a per-file SHA-256 manifest. Source accelerograms, executable model scripts and machine paths are excluded. Download a ZIP from the release and extract it to read the tables directly. To verify and restore a whole ZIP from a fresh copy of the project, use Python 3.12 with Requests installed.

```powershell
python -B docs/validation/20261227_DEPTH650_4000/Build/results_archive.py restore startup_M2.zip --dest Restored
```

On the workstation one watcher checks the Studio job status every three minutes. For each finished result it creates a ZIP, tests its contents, uploads it, streams it back and checks the remote SHA-256. It then records the summary, archive URL, hashes and check state in `Build/Published` on main. The naming convention is `window_01_M0.zip` through `window_19_M6.zip` for the ranked quick intervals, then `full_Northridge_XY_M0.zip` through `full_Northridge_XY_M6.zip` for any completed full runs. These names describe expected files. A missing file has no verified publication yet. The [storage test](Build/test_results_archive.py) checks corrupt data and restoration using temporary files.

When free space falls below 18 GiB, only a finished `Member_History.f32` with a matching published summary and independently verified download can be offloaded. Its local index, receipt, member checks and all other results stay in place. Opening an offloaded member history in the updated Studio downloads the ZIP and verifies the ZIP, index and recorder hashes before use. Internet access and space for the ZIP and the recorder are required. Keep the original copies of the study inputs separately. The release is a results archive.

## Continuing a long analysis

Use **Hibernate PC…** in the monitor after saving work. Confirming it hibernates the entire workstation. Pausing one solver leaves the computer on. Hibernation stops computation until Windows restores the same session. A restart, forced shutdown or loss of the session can require rerunning the interrupted window. Closing the monitor alone leaves the detached workers running.

Up to three independent analyses can run. Before another launch the dispatcher checks disk, memory and cached coupling demand for the same model. The existing 12 GiB minimum for new starts remains. For this quick batch the storage guard asks running jobs to pause below 2.5 GiB and releases only its own pause markers when at least 5 GiB returns. Original time step, bisection, recording and convergence settings are preserved.

The [postprocessing script](Build/after_windows.py) requires 19 matching windows in each of seven layouts, successful solver completion, finite channels, matched model and reinforcement, unchanged paired motions, energy balance, member coverage, zero relaxed steps and no governing screen exceedance. It then requires a common numerical damper check for M2, M4 and M6 over eight record pairs, two assignments and three property factors (0.85, 1.00, 1.15). This separate reduced-order study uses 96 modes with a mass participation check in each direction. The proposed device receipts remain inactive. Only if all conditions hold does Studio schedule one full simultaneous XY Northridge history per layout. A hold reason is written to `NorthridgeGate.json` in the quick batch folder. The separate Annex B comparison remains visible. Neither the windows nor the sizing calculation establishes physical qualification or design approval.
