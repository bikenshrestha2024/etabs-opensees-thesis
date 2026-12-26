# Gravity-tangent support reactions in response-spectrum analysis

[Source guide](../source/components/nbc105/net20_tangent.py.md) · [Tests](../source/tests/test_net20_tangent.py.md)

## Question and independent check

The NET20 absolute support reactions require two distinct checks. First, subtract reactions from the zero-response spectrum state so the element and nodal channels have the same origin. Second, compare the **signed sum** of support forces with modal inertia before CQC. Summing independently positive CQC envelopes at individual supports would destroy the phase information. The comparison here also leaves the prescribed base-shear scaling unchanged.

[OpenSees ResponseSpectrumAnalysis::solveMode](https://github.com/OpenSees/OpenSees/blob/master/SRC/analysis/analysis/ResponseSpectrumAnalysis.cpp#L510-L534) replaces the trial displacement with the modal field. The [3D PDelta force transformation](https://github.com/OpenSees/OpenSees/blob/master/SRC/coordTransformation/PDeltaCrdTransf3d.cpp#L808-L848) calculates the transverse geometric contribution from the current basic axial force. The [default stiffness transformation](https://github.com/OpenSees/OpenSees/blob/master/SRC/coordTransformation/PDeltaCrdTransf3d.cpp#L925-L943) instead uses the axial force at the state where the stiffness was assembled. The pinned script assembles the eigenproblem after the gravity preload. Calling the spectrum command replaces the displacement state used to recover axial force. Even a numerically exact set of modes can therefore give a different support resultant when evaluated through the ordinary force transformation.

## Calculation

For each support-connected PDelta frame, let x be the original unit chord vector I to J and L its length. Define Δu = uI − uJ for the actual modal trial displacements. The transverse difference is Δu minus x times the dot product x·Δu. Project the unnormalized J-end global force on x to obtain tension-positive N. Save Ng under gravity before the first spectrum call, and recover Nm from the current response before sign normalization.

The added force at I is (Ng − Nm) times the transverse difference divided by L. Add its negative at J. Apply the same normalization sign used by the original modal force recovery. Check the independent support sum of all incident end forces against the revised reaction. This is a linearized geometric term. It introduces no equalizing force based on the measured residual. The implementation rejects offsets, direct frame element loads and the optional consistent PDelta transformation. It only accepts the hashed NET20 sources. The check leaves shell, embedded constraint and master-node actions intact.

For each direction and mode, the normalized signed inertia is generalized mass × spectral acceleration × participation factor in that direction. The residual is this quantity plus the corresponding signed sum of all support reactions. The pre-combination tables use the same normalized modal basis before case-specific participation, eccentricity and final spectrum scaling. For each final case, the comparison uses the original eccentric participation factors, correlation matrix and scale. The ordinary 0.01% relative base-shear criterion remains in force. This is a numerical check of the chosen formulation. It is separate from code compliance, nonlinear response and foundation design.

## Scope

The optional replay writes a new `Tangent20/M*/` directory. It recovers **support actions only**. The archived member-force envelopes cannot be repaired after CQC by rescaling the support resultant. Any full-domain application would have to recover all affected element forces from their own signed modes and repeat the relevant design checks.

## Measured M1 check

For NET20 M1 trial `7a0b57f1fd7e2425e5a3623bbef3f6f46acb91f756ef47257177c4cf5b2b2255`, the raw ULS X centred resultant was 26,665.86045 kN. Tangent recovery gave 26,557.72452 kN against 26,557.72470 kN inertial shear. Across twelve ULS and SLS cases the largest absolute error fell from 108.13575 kN to 0.000725 kN. All periods were unchanged and the incident-end sum differed from the support vector by at most 2.85 × 10⁻¹⁴ in the recorded units. Eighty normalized modes across both profiles had a maximum signed component discrepancy of 0.000104 kN.

The [native Tcl template](../../components/model/portable_linear.tcl) now resolves the geometric transformation from each generated elastic beam's transformation argument and applies this same transverse correction to all matched frames and corresponding supports. The Tcl sidecar file `<state>_base_balance.csv` compares the signed modal sum after CQC with the independent scaled modal inertia. A relative error above 0.0001 is marked OPEN. The [native export audit](NET20_TCL.md) distinguishes full model builds from solved test fixtures.
