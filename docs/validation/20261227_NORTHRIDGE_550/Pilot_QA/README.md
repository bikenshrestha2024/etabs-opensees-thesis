# M6 Northridge startup checks

All three integration grids stopped at 0.020 s of a 39.96 s matched record. **The 0.0025 and 0.00125 s runs passed the project energy check. The 0.005 s run failed it.** These are startup checks only. They cannot establish nonlinear performance, FVD sizing, strength, or code compliance.

| Quantity | 0.005 s step | 0.0025 s step | 0.00125 s step |
| --- | ---: | ---: | ---: |
| Accepted increments | 4 | 8 | 16 |
| States including gravity | 5 | 9 | 17 |
| FVD rows at accepted states | 200 | 360 | 680 |
| Maximum absolute support-based shear X, kN | 13.732 | 13.747 | 13.749 |
| Maximum absolute support-based shear Y, kN | 189.976 | 190.526 | 190.675 |
| Peak input energy, kJ | 0.02262830 | 0.02167488 | 0.02143646 |
| Maximum absolute residual, kJ | 0.001312276 | 0.000328248 | 0.000082075 |
| Residual / peak input, project tolerance 5% | 5.79927% FAIL | 1.51442% PASS | 0.38287% PASS |
| Difference between support and first-storey X resultants, kN | 0.281 | 0.275 | 0.273 |
| Difference between support and first-storey Y resultants, kN | 2.567 | 2.564 | 2.564 |

## What the records verify

- The same M6 model, designed bars, wall boundaries, coupling strengths and motions were used. The integration step and case paths differ. The half-step run also recorded the requested core settings and used corrected device-energy grouping. All eight identity files compared with the original run are byte-identical, including the implemented reinforcement, damping assignment and material bindings. Both commands apply RSN1086 Sylmar 090 along X and 360 along Y, simultaneous, scale 1, g to m/s² once. Both saved ground channels agree with input interpolation at every step. Only the first two of 1,999 ordinates enter this interval.
- All three runs report 40 modes and T1 = 2.113906256 s. Each axis reaches 90% cumulative mass. Gravity reached 287,462.885912 kN. Rounding in the support CSV changes the summed vertical reaction by 0.000025 kN. All six reaction components after subtracting gravity reproduce the building channels within 0.000041 kN or kN m. The 25 storey cuts also reproduce their own signed group sums.
- Beam and column hoop diameter and pitch match the design at 3,750 segment assignments across 225 sections. The recorded confined and cover laws are Concrete04 and Concrete01. All 3,200 wall segments have a 36 mm plate assignment with 564 mm scheduled net concrete. Wall-boundary status remains research-only. All 3,300 beam segments use the model’s 0.00001 axial stiffness factor, which is relevant to load transfer.
- Opening coordinates independently match 100 design strengths with 100 explicit coupling hinges. Each nominal capacity times 0.87 matches its design strength. The 200 former header panels are absent from active wall tags. The strength file retains an earlier elastic candidate label LEGACY_GROSS_SHELL. Its elastic_vu_kN is distinct from the designed strength used to build the hinges.
- Forty source X-diagonal legs were removed before gravity. Lower ends and shared upper beam midpoints match 20 inverted-V pairs, ten on each of levels 13 and 25. Each leg uses Cd 5200, alpha 0.4, K 362,478.461 kN/m. The remaining 72 CHS members are 406.4 × 20 mm without ribs. All FVD forces, velocities, displacements and sample counts agree with the recorded peaks. Qualification and work sign remain unverified.

## Coverage and outstanding checks

**Element tags.** The live inventory contains 18,578 elements. All 445 native envelope files have the expected three finite rows and channel counts. Their 17,222 unique tags cover beam and column segments, representative CHS elements, wall concrete, plates and slabs. Separate channels cover the 100 coupling hinges and 40 FVDs, making 17,362 disjoint primary tags. The remaining 1,216 elements are auxiliary links, constraints and subelements. The signed final frame file has 7,644 end rows for 3,822 frame tags. ShellDKGQ transverse shear must be recovered by nodal cuts. The source element map still lists 40 removed hosts and omits FVDs. Use Full_Recorder_Index.json plus Supplemental_FVD_Installation.json for active channels.

**Sampling.** The member binary file has 94,118 columns but only two samples, at 0 and 0.020 s. Support, device and selected histories include all accepted states. Component history mode is off. There is no complete six-degree-of-freedom history for every node or separate response history for each auxiliary element.

**Base scope.** A fourth run repeated the 2.5 ms steps with independent base channels. [The free-body check](Base/FreeBody.csv) reconciles the support and first-storey cut in both directions at all nine states. The support counts remain 18 frame bases and 14 wall nodes. The other 65 base nodes belong to the wall mesh. The active OpenSees lumped mass in each horizontal direction on the base plane is 22.387688 t. The source node list has a different mass basis and must not be substituted here.

For this [uniform excitation](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/uniformExcitationPattern.html), hold all other loads fixed and take increments from t = 0. Ordinary nodal reactions include the negative of the applied nodal load. Sum support and mesh reactions, then subtract the base mass times the change in ground acceleration. In Y at 0.020 s, 190.525968 + 0.178937 − 2.743094 = 187.961812 kN. The maximum absolute residual across 18 comparisons is 3.82 × 10⁻⁸ kN. The separate damping and absolute inertia columns are diagnostic. Adding them again would mix definitions. See [OpenSees Node::resetReactionForce](https://github.com/OpenSees/OpenSees/blob/master/SRC/domain/node/Node.cpp) and [the observations](Base/Base_Motion_Audit.csv).

This establishes the short transient force identity. It does not alter the measured reactions or explain the separate MRSM discrepancy. To repeat the arithmetic, call `components.nonlinear_time_history.energy_balance.base_motion_check` on the Base directory.

**Energy scope.** The original and finest runs retained the old recorder, with device_element_count of 1,228. It includes all elements excluded from the structural Rayleigh group, including 144 force-based pieces, 244 zero-length elements, 200 embedded-node elements, 600 elastic beams and 40 FVD links. The grouped device work therefore includes non-FVD terms. The FVD-only row in Energy_By_Member_Kind.csv ends at 3.29e−12 and 2.42e−12 kJ, respectively. The half-step pilot used the revised recorder, separating the 40 damper tags from the other 18,538 element tags. Its device work tracks the independent sum of damper work within 1.35e−25 kJ at all nine states. The stiffness damping exclusion list still contains the same 1,228 tags. The grouping only affects attribution. Total energy uses both groups.

**Integration sensitivity.** The recorded residual equals input plus gravity work minus kinetic energy, Rayleigh work and both element-work groups. Dividing its largest absolute value by peak absolute input reproduces all three recorded statuses. The absolute residual falls by a factor of 4.00 when the step halves and 15.99 when it falls to one quarter. The short ramp also permits a check of input quadrature. With step h and initial power zero, reconstruct P_i = 2 ΔE_i/h − P_(i−1) from trapezoidal input power. Both accelerations scale with i on this first interval. Assuming zero initial velocity, define q_0 = 0 and q_i = P_i/i. An alternative mean-force times mean-velocity estimate accumulates h(2i−1)(q_i+q_(i−1))/4. Holding other terms fixed leaves −9.54e−6, −2.46e−6 and −6.17e−7 kJ residuals. This isolates a likely startup quadrature effect. It does not replace the recorded check or extend beyond the first interval.

## Reproduction

Run `python verify_pilot.py`, `python verify_pilot.py --half` and `python verify_pilot.py --fine` using etabs_env312 from this folder with the original study directories available. The script uses NumPy and opens saved files read-only. It launches no solver. Coarse tables are here and refined tables in [Half](Half) and [Fine](Fine). [Comparison.csv](Comparison.csv) lists all three run IDs. [Checks.csv](Checks.csv), [Half/Checks.csv](Half/Checks.csv) and [Fine/Checks.csv](Fine/Checks.csv) contain the individual tests. Reactions.csv, BaseCut.csv, BaseNodes.csv, Couplings.csv and InputWorkSensitivity.csv give the independent calculations for each step size.
