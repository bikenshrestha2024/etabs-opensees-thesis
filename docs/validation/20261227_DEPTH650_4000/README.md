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

On the analysis workstation, run `python -B ../outputs/Depth650_4000/Build/quick_gui.py monitor` from the repository in the project Conda environment. This opens the existing queue. Do not start it again. With the window closed the independent job continues. The queue dispatches up to two workers and checks disk and memory before new work. The time column measures analysis seconds from the start of each piece.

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
