# Local transient replay of U-shaped wall cuts

Stage [m6_pier_dynamic.py](m6_pier_dynamic.py) beside the private `m6_pier.py` and `edge_history.py` in One_Metre. Use its prepared Python 3.12 environment, set `KOBE_REVIEW_WORKER=1` and point `KOBE_WORKER_REPO` to the matching repository. Run `python -B m6_pier_dynamic.py YX` and then `python -B m6_pier_dynamic.py XY` in separate processes. Existing files are protected. Select a subset with `--only rayleigh_10ms rayleigh_5ms` or `--only mass_10ms mass_5ms`. Each variant builds and wipes its own local domain.

## Scope

The YX replay takes the west U at storey 4 through 2.70 s. The XY replay takes the east U at storey 10 from XY_02 through 2.80 s. These are the selected static diagnostic horizons. The script checks the staged model hash, builder hash and accepted endpoint. It reuses the 50 original ShellMITC4 panels, checks all 40 confined section definitions against that case's saved panel assignments and retains the original FSAM material.

The lower cut is fixed. The eleven top nodes receive UX, UY and RZ derived from floor-to-floor drift and twist about the diaphragm centre. Remaining upper degrees of freedom are free. A five-step static ramp applies the same axial force estimate as the earlier `m6_pier` tests. That estimate distributes wall group forces by tributary length. The dynamic clock starts after the ramp. Frame and slab restraint, adjacent headers, actual pier force histories and common lower-floor acceleration are absent.

## Input and time stepping

The script selects all recorded 10 ms knots, discards extra substeps and uses a piecewise-linear path at both resolutions. It checks the applied displacements and twist on every committed step against this interpolant. `motion_sha256` covers the retained time, X drift, Y drift and relative rotation columns in little-endian float64 order. The static scripts use all recorded knots, so comparisons after extra substeps also reflect a difference in interpolation.

Translational masses use the selected wall self-weight shares divided by 9.81, checked against panel volume and unit weight. No adjoining floor mass is imported. One series uses inertia alone. Another uses the original mass and initial-stiffness Rayleigh coefficients from the building receipt, without a local modal fit. Prescribed displacements constrain the top directly. Boundary velocities and accelerations are not independently supplied. This is a sensitivity test of the free equations under the imposed path.

The [transient setup](../../components/nonlinear_time_history/runner_and_gui.py) uses average-acceleration Newmark with gamma 0.5 and beta 0.25, Transformation constraints, UmfPack, Newton and a 1e-8 displacement increment test with 48 iterations. On failure the solver tries line search at the same interval, then up to six halvings. After an accepted reduced step it attempts the remainder to the next 10 ms or 5 ms grid instant. The script checks rollback time. Exhausting retries stops that variant at the previous commit.

The diagnostic also stops a variant at 64 cumulative rejections. A `retry_budget` stop records the last accepted time before this limit. A `cutback_exhausted` stop means one interval failed all eight attempts. The original YX 10 ms inertia-only receipt predates the stop label and exhausted cutbacks after 30 rejections.

## Reading the evidence

Each JSON file records the local time reached, rejections, mass, axial proxy, damping coefficients and absolute peaks. The matching CSV lists each committed time, actual increment, largest top displacement or twist discrepancy, iterations, maximum absolute solver RHS entry, largest free force and moment from dynamic reactions and signed lower-cut reaction forces. The raw RHS combines force and moment channels. Assess the separated kN and kN·m residuals before interpreting displacement convergence. The reported cut forces are local. The trial cannot diagnose structural collapse or certify the full building.

## Observed results

Values in each pair correspond to nominal 10 ms and 5 ms steps. The transient path omitted 18 extra recorded states for YX and 16 for XY. All committed boundary errors were below 2.1e-17 m or rad.

| Wall cut | Last static time (s) | Inertia only (s) | Rayleigh (s) | Rayleigh rejections | Peak free force residual (kN), Rayleigh |
| --- | --- | --- | --- | --- | --- |
| YX west 4 | 2.7000 / 2.4254 | 2.3703 / 1.6958 | 2.70 / 2.70 | 21 / 31 | 111.88 / 110.94 |
| XY east 10 | 2.0402 / 2.0378 | 2.0477 / 2.0056 | 2.80 / 2.80 | 26 / 20 | 52.40 / 65.48 |

The static pair used the recorded increments and their halves. Both damped transients reached the local target with unchanged sections. Smaller nominal steps alone did not recover either inertia-only case. Three inertia-only runs reached the diagnostic retry budget. At the YX peak both damped runs showed a free force residual above 110 kN at 2.41 s. These accepted steps meet the displacement test, leaving force equilibrium unresolved.

Run `python -B -m unittest discover -s tests -p test_m6_pier_dynamic.py -v` from the repository for the [clock and mass tests](../../tests/test_m6_pier_dynamic.py).

## Additional YX east corner probes

Use `python m6_pier_dynamic.py YX --yx-east 18 --only rayleigh_10ms rayleigh_5ms` and repeat separately at level 16. The prescribed history stops at 2.74 s. The lower-row corner is 4311 on level 18 or 4372 on level 16. The 10 ms and 5 ms level 18 runs reached 2.74 s with 2 and 26 rejections. At level 16 the 10 ms case recorded a nonphysical extreme at 1.81 s and the 5 ms case stopped at 1.75375 s. Exclude these two cases from demand interpretation. The [additional traces](m6_pier_trace.py.md) repeat them with element-level queries.


## Combined wall cut

The optional attachment builds the [two-pier opening 473 control](m6_joint215.py.md) before the gravity path and records signed end forces at each accepted state. Other tests retain their individual cut checks. Only callers setting `gross_force_kN` stop after the first gross free-force outlier and keep the offending row. The [jamb controls](m6_jambs.py.md) use this option. No building solver settings change.

## Prescribed-clock trial

The optional step_trial tuple sets the local integration interval, NormDispIncr tolerance and maximum iterations. It requires the recorded input knots and a split of one. The original endpoint is always retained even when it falls between grid times. The full history remains prescribed. See [local and building controls](m6_direct_trial.py.md).
