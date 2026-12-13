# Lintel shear demand in OpenSees

**Python source:** [lintel_demand_opensees.py](../../../../components/model/lintel_demand_opensees.py)
**Current Git blob SHA:** a3833a1aba952e601933a498b326fc7d806c6350

## Running a case

For the [Storey 13 study](../../../validation/OUTRIGGER_STOREY_DATA_REGISTER.md#storey-13-lintel-case), set **Expected outrigger storey** to 13 and select the corresponding export. The field checks geometry. It does not relocate braces. Use the current runtime with a reviewed export and a project spectrum. In the nonlinear history window choose the model, Python interpreter, support and mass options, limit state and TBI or Naish coupling beams. Select **Spectrum JSON**, set **Vu modes** (default 30), then select **Analyze lintel Vu in OpenSees**. The button changes to **Cancel Vu analysis** while the native process is active. The equivalent command from the repository root is

```sh
python -m components.model.lintel_demand_opensees --folder CASE --spectrum SPECTRUM.json --basis TBI --expect-outrigger-storey 13 --nmodes 30 --out CASE/Lintel_Vu_OpenSees_Elastic.json
```

Supply soil, Z, I and limit_state. ULS uses rmu and omegau. SLS uses omegas. Damping is a fraction with a default and upper limit of 0.05. Verify the actual site, structural system and project-specific spectrum before interpreting a result.

## What the result means

1. Assembly converts each listed lintel using the same topology as the [hinge stage](lintel_beam_hinge.py.md). Its elastic stage has a stiff mid-span spring. L046 PEER TBI Table 4-3 and L112 Naish et al. describe the source stiffness assumptions.
2. An unpreloaded assembly still contains linear gravity patterns. Removing those patterns before any unit load step isolates the signed modal response. Seismic nodal mass remains in the domain. The tool owns and clears that domain.
3. The shared eigen solver supplies frequencies. Each mode uses the signed static forces Γ Sa M φ and the third global force component at the identified zero-length element. The shared MRSM implementation combines modal shears by CQC separately in X and Y. Vu is the larger directional envelope in kN. The tool stops at frequencies requiring a missing-mass correction.
4. [NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) §7.3 requires at least 90% mass in each direction under consideration. The JSON records unrounded ratios, the first qualifying mode per axis and all periods. The CLI exits with code 2 for insufficient coverage. Increase modes and rerun. Only a passing two-axis result is eligible for hinge sizing.
5. The result records the outrigger and cap levels read from the assembled geometry. A mismatch with the bundled Storey 13 ETABS case leaves the computed modal results separate, marks `ETABS_MODEL_MISMATCH` and omits deltas. For a matching case the comparison matches each object to the recorded ETABS envelope by story and confirmed bay. The signed difference is OpenSees minus ETABS. Review the reference digest and the comparison status. ETABS includes design combinations. This diagnostic omits §7.5 scaling, gravity shear, accidental eccentricity and P-Delta. Neither matching the reference range nor passing the mass check establishes design acceptance.

## Historical Storey 23 verification only

**Excluded from Storey 13 results.** The following software checks were performed on the historical V156 archive. Its braces are at Storey 23. Do not use the periods, sensitivity or mass percentages below for the mid-height study.

The frozen V156 export has **two independent problems**. The stored config contains an extra `floor_subdivisions` setting and fails the byte-level identity check. Even a byte-matched historical config leaves all 11,072 nodal masses inconsistent with the current acceleration constant. Do not change the hash, substitute a config, edit masses or run the embedded runtime. Rebuild in a fresh folder from the reviewed source audits.

The current analysis selects `SEISMIC_SOURCE` for the elastic build, then restores both incoming environment settings. It checks the NBC §5.2 Table 5-1 factor and nodal ledger report before solving. Each modal JSON now carries `load_case_purpose_audit`. Regenerate older results before selecting them for a hinge. The full 1D+1L benchmark remains separate.

### Reproduction

From the repository root with OpenSeesPy, NumPy, SciPy and pytest installed, run the following in a clean environment. Allow several minutes and sufficient memory for a full 3D sparse solve.

```sh
RUN_V156_LINK_SWEEP=1 python -m pytest -q -s tests/test_lintel_beam_hinge_20261213.py -k rebuilt_v156
```

The opt-in test copies only the seven source inputs into a temporary directory, calls `prepare_complete_export` and solves each case on a fresh domain. It never writes into V156. No spectrum is needed to compare periods. The following results used Linux, OpenSeesPy 3.8.0 and the Storey 23 outrigger with Storey 25 cap truss. The isolated rebuilt data SHA-256 was `87b1d859cda13429d71fe1716ef20779f59d65e56ae2c7316ad5971209b3460c`. Use the hash of your own export for subsequent analyses.

### Mass reconciliation

Matching the unique coordinates at 10⁻⁶ m precision preserved all 11,072 nodal weights within 10⁻⁸ kN. The archived masses recover those weights with 9.80665 m/s². The current export uses the shared 9.81 m/s². Including base masses, both have 286,447.789 kN seismic weight. The mass totals are 29,209.545 and 29,199.571 kN·s²/m respectively.

The archived and rebuilt **source restraint lists** have 97 and 76 entries. The additional 21 historical rows account for 19.909 kN·s²/m of horizontal mass at the historical acceleration. This changes which masses the distributed operator excludes. The earlier active total of 29,013.409 therefore cannot be corrected by a uniform acceleration ratio alone. Both rebuilt elastic cases have identical mass arrays, with 29,023.403 kN·s²/m per horizontal axis. The actual support set has 32 physical supports. The 44 wall mesh points still require native force-transfer verification.

### Force recovery check

A separate diagnostic set Sa to a constant 1 m/s² in memory, used no project spectrum and saved no design demands. For each of 30 modes, both horizontal inputs and all 100 lintels, compare the signed static response with the eigenvector solution **before CQC**. At the first node of the two-node elastic shear spring, the predicted global Z force is k₃(φᵢz − φⱼz)Γ Sa / λ. This follows from Kφ = λMφ with the same nodal loads used in the static analysis. Use the actual element node order and the elastic zero-length stiffness from the builder.

Across 6,000 signed comparisons, the maximum absolute difference was 9.34 × 10⁻⁶ kN or less. The 2-norm of the difference divided by the 2-norm of the predictions was 2.79 × 10⁻⁹. The comparison checks force recovery and axis isolation within one elastic model. An approved spectrum, matching model and compatible ETABS load combinations are still required for project Vu.

### Modal identity and sensitivity

The unpreloaded ULS cases use the legacy gross shell basis, distributed mass and the same physical support selection. All nine historical sparse solves had relative residuals below 4 × 10⁻⁷. OpenSees `modalProperties` agreed with the direct X/Y summation at 30 modes. Mode 1 has about 70% Y participation and mode 2 about 71–72% X. Mode 3 is predominantly torsional, carrying 80.79% of rotational mass about Z for shells and 79.94% for TBI. The +15.40% period change therefore calls for checking torsional restraint and wall coupling against the native model. The diagonal mass-weighted modal assurance criteria for the first three modes were 0.999999, 0.999868 and 0.999861. The observed shifts are consistent with a change in stiffness at fixed mass without mode swapping.

| Elastic case | Elements | T1 (s) | T2 (s) | T3 (s) | X at 30 modes | Y at 30 modes |
|---|---:|---:|---:|---:|---:|---:|
| Shell | 14,262 | 2.415157 | 1.701935 | 1.225229 | 92.56% | 92.43% |
| TBI beams | 14,962 | 2.397042 | 1.752154 | 1.413895 | 92.90% | 92.44% |
| Change in period | | −0.75% | +2.95% | +15.40% | | |

The test scales area only for the vertical links intercepted during test assembly. Each row uses the same bending and torsional properties. Multipliers are relative to the implemented 10 m². These intentionally large perturbations diagnose constraint sensitivity. They have no standing as proposed section sizes.

| 400 pier-end links | 200 midspan links | T1 (s) |
|---:|---:|---:|
| 1 | 1 | 2.397042 |
| 0.01 | 1 | 2.421861 |
| 1 | 0.01 | 2.397043 |
| 0.01 | 0.01 | 2.422041 |
| 4 | 4 | 2.396141 |
| 10 | 10 | 2.395954 |

Lowering pier-end axial stiffness alone reverses the T1 shift. The midspan-only change is about 0.00000031 s. Increasing both groups tenfold shortens T1 by only 0.00109 s. This localizes the effect to axial restraint at the pier edges. It does not establish which edge kinematics describe the actual connection.

For a simple mode at fixed mass, differentiating Kφ = λMφ gives d ln T / d ln A = −Σ[(EA/L)(Δφz)²] / (2λφᵀMφ) over the vertical links whose area varies. Pier-end axial energy gives −0.00048743 for mode 1. A separate log secant between 0.95 and 1.05 times the nominal area gives −0.00048816. All three modes agree within 0.2% relative difference. The test allows 1% for finite differences and solver variation. These are numerical checks only. Keep the nominal stiffness pending a matched native comparison and review of wall-edge constraints.
