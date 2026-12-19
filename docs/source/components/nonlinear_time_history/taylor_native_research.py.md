# Native Taylor FVD research prefix

Run from the repository root with a clean converted building, a completed Taylor sizing workbook and the two registered components in A/B order. Use `--check-only` to inspect the inputs before creating a case. Set the diagnostic duration to a positive, sample-aligned prefix of at most one second. Repeat in a fresh destination for the swapped orientation.

```powershell
python -m components.nonlinear_time_history.taylor_native_research CLEAN_EXPORT SIZED.xlsx MATCHED_A.txt MATCHED_B.txt RESEARCH_XY --orientation XY --duration-s 0.25
```

The runner binds the workbook to the selected layout's unique brace segments and checks all native endpoints before replacing elements. It copies the exact source files into its output directory and rebuilds the elastic 3D assembly with the 32 physical supports and configured seismic preload. The native `ViscousDamper` links act along the original brace chords. It freezes converged gravity, then applies the registered accelerations in both horizontal directions using Newmark integration. This diagnostic isolates the links' dissipation with no proportional structural damping. The signed initial earthquake P-Delta cases, detailed connection geometry and physical device qualification require separate verification. The design-run engineering review gate is unchanged.

`Native_Trial_Summary.json` records the workbook, model and motion fingerprints, accepted steps, status and peak native force. `Native_Device_History.csv` retains native basic force and axis-relative kinematics at each accepted step. `Native_Link_Demands.csv` summarizes those measurements within the recorded prefix. A successful trial requires a finite change in force from the frozen gravity state on every device. Report these data as a native research prefix when comparing them with full-record reduced-order demands.

M2 uses all 20 outrigger diagonals without a belt or cap. It maps the eight X positions one bay inward and keeps the twelve Y positions. M4 uses the original twenty positions at the outrigger storey. M6 also includes the twenty cap positions. The [geometry check](../sections/fvd_placement.py.md) resolves actual source objects, endpoints and solver tags for each assembly. Incomplete assignments stop the trial before replacement. The four conventional layouts use zero devices in the comparison and cannot run the Taylor device trial.

## Comparing the seven saved outrigger layouts

1. Load each layout's frozen conversion and verify its physical support tags, frame and wall definitions, nodal mass, seismic gravity and assigned device inventory. An elastic native spectrum solve can provide layout-specific coupling-beam demands when the underlying frame geometry changes.
2. Use fresh XY and YX attempts on each layout. Keep the registered acceleration pair, convergence tolerance, local mesh settings and diagnostic end time common. A historical accepted-step sequence can be replayed only in the matching assembly with its original preload, mass, damping, input motion and device assignment.
3. Record accepted time and the selected solver and step size. Archive displacement-test history, assembled residuals, wall forces and strains, slab transfer, hinge response, storey drift, device force and stroke, and structural, damping and input work. Compare local refinements and time steps over their common accepted interval.
4. Independently verify support and diaphragm equations, releases and connection geometry. Check cyclic component behavior and Maxwell rollback evidence before changing the corresponding properties. Verify gravity-loaded periods, reaction totals, damping and input orientation before interpreting a solver comparison.
5. Register terminal receipts with the owning model and keep earlier attempts available. A missing recent heartbeat calls for a worker and output check. Report capacity constraints separately from solver rejections. Estimate finish time from accepted increments and display it through the [linked progress receipt](../ui/opensees_studio_runs.py.md).

[OpenSees ASDShellQ4](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ASDShellQ4.html) · [OpenSees Newton line search](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/NewtonLineSearch.html) · [OpenSees UniformExcitation](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/uniformExcitationPattern.html)

[OpenSees Maxwell material](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html) · [Taylor case workflow](taylor_case.py.md) · [Device recorder](device_recording.py.md)

### Matched excitation and numerical checks

The native trial now reads back the applied X and Y acceleration factors after each
successful step. The [Path series](https://openseespydoc.readthedocs.io/en/latest/src/pathTs.html)
uses its last value to avoid end-sample loss through floating-point rounding.
The registered duration remains the limit. The
[layout recorder and time grid](pilot_recording.py.md) describe the separate
full-building research workflow. Preserve the gravity-loaded configuration,
motion hashes and scale, actual device substitutions and support tags for each
attempt. Use checkpoints at 3.31 s, 5 s and the registered endpoint. Compare
force and moment residuals separately, track equations whose units cannot be
identified, and archive the maximum energy imbalance normalized by peak
absolute earthquake input. A failed convergence replay is incomplete even
when its rounded percentage displays 100%.

The example in [NIST GCR 17-917-46v3, Appendix B.4.7](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v3.pdf#page=100)
uses 2.5% at 1.5 and 0.25 times the first period. This supplies a research
sensitivity case. Keep inherent damping, explicit damper work and the damping
basis of the spectrum used to estimate coupling-beam shear separate.
Reconcile the adopted assumptions with NBC 105:2025 before using them for design.

### Graded opening sensitivity

`replace_opening_cells` accepts a reviewed list of parent sections and ordered
child nodes in a fresh, unloaded research domain. It checks the entire
ShellMITC4 inventory before removing any element. It creates each ASDShellQ4
under the same tag with the same node order and assigned layered section.
The caller explicitly selects enhanced assumed strains or `-noeas`. The
[OpenSees element reference](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ASDShellQ4.html)
describes this membrane option separately from drilling stabilization.
Discard any partially rebuilt domain if a native command fails.

For a failure investigation, map rejected rotational corrections to the
incident wall cells. Compare the initial and current tangents in independent
small tests, then apply positive loads and constrained cyclic reversals to
both individual cells and connected walls. A zero-time matrix query and a
positive-time dynamic increment can give different results. Compare shear,
axial reaction, drift and residuals over the same accepted input interval.
Preserve the unmodified trial as a reference. Disabling enhanced strains is
a separate sensitivity case whose force and deformation response needs
validation in the full model. Do not tune the reinforcement or soften the
convergence tolerance to obtain a completion flag.

## Separate floor and wall choices

For the next matched research comparison, select layered `ShellMITC4` for RC shear walls and `ShellDKGQ` with elastic membrane and plate action for confirmed conventional thin slabs. The two roles can also share a shell formulation if it passes the checks for each role. [Xie et al. (2014), p. 2](https://itc.scix.net/pdfs/w78-2014-paper-148.pdf#page=2) use MITC4 to integrate reinforced concrete layers and study coupled walls. [PEER 2024/11](https://peer.berkeley.edu/publications/2024-11) illustrates the need for calibration of layered wall response, especially when transferring a model to other reinforcement layouts and failure modes.

In a fresh trial, pass `thin_floor_audit=area_csv.read_bytes()` to `_build_trial_domain` with the reviewed RC inputs. [The assembly guide](../model/assembly.py.md) describes the checks. The returned report and `Thin_Floor_Trial.json` record the CSV digest, panel and object counts, formulation, section and bending ratio. Use a new result directory for each combination. Omitting the audit preserves the original floor formulation. This option leaves the wall builder to the caller. Use the layered wall builder to define concrete, steel and verified boundary zones. Retain the MITC4 opening children for that comparison. Calling `replace_opening_cells` selects an alternate opening formulation. Verify the final native wall tags and material inventory in both cases.

Change one variable per run. First compare opening formulations with unchanged slabs. Then compare the floor formulations on exactly the same wall mesh. Keep physical supports, device locations, coupling beams, seismic initialization, motion, damping and solver settings identical for the pair. Compare the gravity force path, periods, wall resultants and strains, coupling rotations, residuals and energy histories. Test mesh refinement and diaphragm flexibility separately. The choice is a research candidate. It carries no assertion of full-record convergence or engineering acceptance.
