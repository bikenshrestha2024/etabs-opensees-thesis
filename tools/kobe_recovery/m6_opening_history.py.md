# Check force transfer across the openings

The M6 reversal trials and new [Direct runs](m6_direct_trial.py.md) write one row per opening to `Opening_Shears.csv` after gravity and at every accepted dynamic time, including subdivisions. Expect 100 unique spring tags at time zero and each subsequent time in `Committed_Iterations.csv`. Filter by object 829 or 474 to compare an opening at the nearest accepted steps bracketing a rejection. The file contains no rejected trial states.

The signed shear is the global Z resisting force at end J. Slip is UZ at J minus UZ at I. The reversal marker detects a change in the sign of successive nonzero slip increments. A crossing of zero shear alone does not count as a reversal. Very small motions can trigger the marker. It cannot establish yielding.

Signed work integrates force against slip by trapezoids from the gravity equilibrium. Open histories contain recoverable work. Do not add this quantity to a global balance that already includes the spring.

## Native tangent in new Direct runs

The [header builder](../../components/model/lintel_beam_hinge.py#L547-L552) puts the Hysteretic shear spring first, in global direction 3. The remaining five materials restrain the other directions. Direct uses one `eleResponse(tag, "material", 1, "stressStrainTangent")` call per hinge per accepted state. The [zeroLength material index](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/element/zeroLength/ZeroLength.cpp#L1511-L1519) is one-based. The [response order](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/uniaxial/UniaxialMaterial.cpp#L369-L373) is shear in kN, slip in m and tangent in kN/m for this spring. Direct appends `tangent_kN_per_m` after the original eleven columns.

The gravity sample checks the material shear against both opposite element end forces and the slip against the nodal difference for every spring. Later samples use the native triplet alone. A zero tangent can indicate a plateau and a negative tangent can occur during softening. Record both. A missing or nonfinite response stops recording before writing the affected batch. The reported tangent is the [material tangent](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/uniaxial/HystereticMaterial.cpp#L257-L273) at the accepted state. Failed trial tangents and the algorithm's effective system matrix cannot be recovered from this field.

The isolated OpenSeesPy 3.8.0 test in [test_m6_direct_openings.py](../../tests/test_m6_direct_openings.py) checks a synthetic six-material spring. At prescribed slips of 0.5, 2, 4 and 3.5 mm the measured tangent was 10,000, 0, −1,000 and 10,000 kN/m, respectively. This verifies the response convention for the test material only.

## Existing reversal diagnostic

The default recorder keeps its original columns and checks equal and opposite vertical end forces at each step. The separate reversal diagnostic invokes `screen_equilibrium`. A free force above the entire applied preload triggers a permanent `Residual_Review.json` and disqualifies automatic completion of that diagnostic. Smaller residuals still require inspection against local actions. The Direct recorder introduces no new equilibrium test or retry policy.
