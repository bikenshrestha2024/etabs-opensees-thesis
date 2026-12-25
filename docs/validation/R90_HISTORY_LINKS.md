# R90 linear results and history controls

This is the fixed-section comparison for Common480_SHS350x16_R90x14. [Open the reviewed inputs and limits](../../REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/Checks.html). The linked checks use the retained linear solves. The gravity, ULS and SLS domains were rebuilt independently. No building response history was run in this update.

## Open the correct model

1. In the main GUI choose the R90 study and M0 through M6. **All element sizes** shows the saved sections. **Diagonals · Annex B · IS** opens the assignment, force scaling and independent checks. The direct Start button runs linear stages only.
2. From **More tools** use **Check OpenSees mesh · M0–M6** and **Save all 14 Studio projects**. Open the linked project launcher for either edition. Its **Direct OpenSeesPy** dock runs the thesis workflow. Native Run uses the review tree and cannot reproduce these calculations. The local launchers require the private exports and the project environment. GitHub carries code and reviewed tables.
3. **LTHA / NLTHA controls** opens a separate window. History stages start unchecked. Select an event, XY or YX and the history limit state. A linked job requires a matching review, eight matched pairs and current load and placement receipts. It schedules ESM before MRSM for the requested state even if only a history was selected. **NLTHA · pinching** opens the dedicated nonlinear controls. Avoid duplicate starts during an existing queue.
4. LTHA reads ESM periods and checks its independently solved damping periods against the MRSM modal reference. It omits the replacement steel and gives no viscous credit. Nonlinear RC with DESIGNED steel reads the saved design for this model, checks the 49-case inventory and 100 coupling beams, and uses the matched site for hinge sizing. The separate M5 linear cage proposal does not silently replace a saved nonlinear schedule. Check the archived design hash before comparing history trials. Neither history receives the initial factored state or the MRSM force multiplier. Record selection, scaling adequacy, nonlinear damping, time step, convergence and final device qualification still require their own checks.

## Assignment and force checks

|Layout|Active steel legs|FVD legs|Belt at 13|Cap at 25|
|---|---:|---:|---|---|
|M0|0|0|No|No|
|M1|20|0|No|No|
|M2|0|20|No|No|
|M3|56|0|Yes|No|
|M4|36|20|Yes|No|
|M5|112|0|Yes|Yes|
|M6|72|40|Yes|Yes|

The outrigger is at storey 13 in M1–M6. Inverted-V steel uses SHS 350 × 350 × 16 mm with four 90 × 14 mm ribs. Each fitted damper uses Cd 5200 kN/(m/s)^0.4 and exponent 0.4. [Selection.csv](../../REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/Selection.csv) gives the stiffness and sizing envelope. The model stores host placeholders. They must be omitted from the elastic domain and replaced once for the damped runs.

Each domain has 32 physical supports, 11,272 nodes, 10,600 shell elements and 1,200 connectors. Check full 1.0D + 1.0L gravity independently of seismic weight. BIS, *IS 16700:2023*, §7.2(d) supplies the initial 1.2D + 0.5L ± 1.5E sensitivity for both axes and both eccentricities. The eight signed cases are separate from the 49 design combinations per layout.

Government of Nepal, DUDBC, *NBC 105:2025, Seismic Design of Buildings in Nepal*, §§5.1.3, 5.6, 7.1–7.5 and 8.1, printed pp. 30, 37 and 40–43. For each state, axis and eccentricity the audit checks model identities, modal mass ≥90%, seismic weight, period, site and ESM reference shear. The 84 force factors are max(1, V_ESM / V_modal) from 1.281417 to 1.647400. The §7.5 displacement factor stays 1.0. The history input file records the source digests and six response-spectrum cases for its state. An explicit run must supply both static and spectrum files. Standalone damped controls use the matched review. A source reference documents provenance, it does not certify performance.

## Fixed sizes and remaining limits

[Earlier section checks and assumptions](R90_FIXED_SECTIONS.md) describe the axial projection, effective depth, tension classification, grade and detailing limits. The extra trials hold gravity fixed.

* NBC Annex B §6.2, p. 94, applied as an adjoining-member sensitivity. For the 46 flagged ULS ESM members, the trial grades clear the interaction screen at earthquake factors 1, 1.375 and 2. At the full 2.75 there are 46 Fe500 and 44 Fe550 flags. Do not substitute a lower factor to clear this screen. The previous MRSM replay including the M5 proposal has zero. Applicability of the steel-frame check to adjacent RC requires system review.
* IS 16700 §8.5.8, p. 13 and IS 456 Table 20, independent comparison. ULS MRSM has 350 pier and 388 coupling beam flags. ULS ESM has 419 and 452 respectively. Even at an optimistic full depth the counts are 182 and 320 for MRSM and 308 and 416 for ESM. At fixed shear, width and stress limit, more reinforcement cannot remedy those gross-section excesses. ShearBounds.csv gives the minimum demand reduction for the worst member in each group. The gross bound is not an acceptable design depth. Keep SLS diagnostic and avoid summing flags across methods.

## Cyclic fit for a research sensitivity

Sergio E. Godínez, José I. Restrepo, Rodolfo Álvarez and Nelson M. Ángel, [Nonlinear Hysteretic Truss Model for Diagonally Reinforced Concrete Coupling Beams](https://doi.org/10.14359/51751791), ACI Structural Journal 123(6), 2026. Use the ordered partial traces from the authors’ repository at revision a46c9ade, [D80-1.5](https://github.com/SGodinez92/TrussModel_DRCB/blob/a46c9ade2b3bfe06495e088b9fed052d60fa6e37/D80-1.5/TrussModel/D80-1.5_partial.txt) and [D80-2.5](https://github.com/SGodinez92/TrussModel_DRCB/blob/a46c9ade2b3bfe06495e088b9fed052d60fa6e37/D80-2.5/TrussModel/D80-2.5_partial.txt). The following fit is a project calculation using those traces. It does not implement the paper's truss model.

Normalize force by the median absolute first eight peaks and estimate elastic compliance from early unloading. Use a normalized hinge in series with the elastic member, initial stiffness ratio 20, representative 2 m span, fixed backbone and zero damage. Fit [OpenSees Hysteretic reloading parameters, Fig. 3.1.8.55](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/Hysteretic.html) by a two-stage grid search on seven reversal intervals at 2–3% in D80-1.5. Resample each branch into 101 equal rotation bins. Minimize mean squared normalized force error. PinchingFit.csv also reports signed normalized work differences, which were outside the objective.

D80_FIT uses pinchX 0.94 and pinchY 0.99. Held-out 4% and 6% normalized force RMSE decreased from 0.125 and 0.293 to 0.112 and 0.282. D80-2.5 improved at 4% and 6% but its 2–3% error rose from 0.097 to 0.103. No project specimen test establishes transfer to the R90 beam, axial restraint or cage. The merged workflow keeps Claude’s TESTED default using P07 and Pinching4. See [Koh et al. 2017, Table 2, p. 308](https://doi.org/10.5000/EESK.2017.21.6.303). Select **Hinge pinching → D80_FIT** or use `--hinge-pinching D80_FIT` for the independent Hysteretic fit. The RMSE baseline is NONE (1,1), called REFERENCE in the original tables. These errors do not compare D80_FIT against TESTED. TRIAL (0.8,0.2) remains illustrative.

## Reproduce without a building history

Use the conda interpreter from the repository root. Set $root to the private study parent and $traces to the two source files' directory. Use fresh output directories. The CLI dry run only prints dependencies.

~~~powershell
$py = 'D:/condaenvs/etabs_env312/python.exe'
& $py -m components.model.linear_domain $root
& $py -m components.model.r90_workflow $root "$root/InputAudit"
& $py -m components.nbc105.r90_checks $root "$root/Linear_review/20261225_155905_533052" "$root/SectionReplay"
& $py -m components.sections.r90_pinching $traces
& $py -m components.model.run_all_checks "$root/M2" --stages LTHA NLTHA_RC --history-state ULS --event Kobe --dry-run
~~~
