# Lintel shear demand in OpenSees

**Python source:** [lintel_demand_opensees.py](../../../../components/model/lintel_demand_opensees.py)

For each unloaded elastic mode the horizontal load is `Gamma_axis × M phi × Sa`.
The solver uses the largest absolute participation with its sign and rescales each
lintel shear by the signed ratio before CQC (NBC 105:2025 §§7.2–7.4, printed
pp. 40–41). A zero participation gives zero shear in that direction. This
algebra applies to this linear sizing step alone. See the [M6 comparison](../../../validation/20261224_DAMPED_COST.md).

## Running a case

Use the current runtime with a reviewed export and a project spectrum. In the nonlinear history window choose the model, Python interpreter, support and mass options, limit state and TBI or Naish coupling beams. Select **Spectrum JSON**, set **Vu modes** (default 30), then select **Analyze lintel Vu in OpenSees**. The button changes to **Cancel Vu analysis** while the native process is active. The equivalent command from the repository root is

```sh
python -m components.model.lintel_demand_opensees --folder CASE --spectrum SPECTRUM.json --basis TBI --nmodes 30 --out CASE/Lintel_Vu_OpenSees_Elastic.json
```

Supply soil, Z, I and limit_state. ULS uses rmu and omegau. SLS uses omegas. Damping is a fraction with a default and upper limit of 0.05. Verify the actual site, structural system and project-specific spectrum before interpreting a result.

## What the result means

1. Assembly converts each listed lintel using the same topology as the [hinge stage](lintel_beam_hinge.py.md). Its elastic stage has a stiff mid-span spring. L046 PEER TBI Table 4-3 and L112 Naish et al. describe the source stiffness assumptions.
2. An unpreloaded assembly still contains linear gravity patterns. Removing those patterns before any unit load step isolates the signed modal response. Seismic nodal mass remains in the domain. The tool owns and clears that domain.
3. The shared eigen solver supplies frequencies. Each mode uses the signed static forces Γ Sa M φ and the third global force component at the identified zero-length element. The shared MRSM implementation combines modal shears by CQC separately in X and Y. Vu is the larger directional envelope in kN. The tool stops at frequencies requiring a missing-mass correction.
4. [NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) §7.3 requires at least 90% mass in each direction under consideration. The JSON records unrounded ratios, the first qualifying mode per axis and all periods. The CLI exits with code 2 for insufficient coverage. Increase modes and rerun. Only a passing two-axis result is eligible for hinge sizing.
5. The comparison checks the storey count and outrigger and cap truss locations first. A different case returns `ETABS_MODEL_MISMATCH` without attaching reference shears. Matching cases use story and confirmed bay for each object. The signed difference is OpenSees minus ETABS. Review the reference digest and the comparison status. ETABS includes design combinations. This diagnostic omits §7.5 scaling, gravity shear, accidental eccentricity and P-Delta. Neither matching the reference range nor passing the mass check establishes design acceptance.

## Reproducing the V156 diagnostic

Keep the frozen saved project intact. Its config adds `floor_subdivisions` set to 4 and fails the data file's byte-level identity check. For an isolated reproduction, copy the top-level V156 JSON inputs into a new scratch folder. In that folder only, use the original config bytes from `Worked_Example_V138/XY_StartUp/isolated_model/OpenSees_Complete_Model_Config_V118.json`. Verify SHA-256 against the data's `config_sha256` before proceeding. The matching digest is `d643463a171b8804556b6019c6099dbaf7e5bd6c14f5c78125749826fea78e51`. Use active code. Do not edit the data hash or run the stale embedded runtime. Rebuild the export for a changed configuration.

The 30-mode ULS diagnostic used 32 physical supports, distributed mass and the legacy gross shell basis. The converted model reached 92.96% in X and 92.50% in Y. The full-building workflow check used a synthetic spectrum and establishes no project Vu. A matched EDB, workbook and approved spectrum are still required for a project comparison.

### Why T1 can shorten

The two builds had identical horizontal nodal mass totals of 29,013.409 kN·s²/m per axis. The first mode remained Y-dominant, with about 70% effective Y mass. Matching mass-weighted eigenvectors at the same original node IDs gave a modal assurance criterion of 0.999999 for mode 1 and above 0.9998 for modes 2 and 3. This rules out a simple mode ordering swap in this check.

| Elastic case | Elements | T1 (s) | T2 (s) | T3 (s) | X mass at 30 | Y mass at 30 |
|---|---:|---:|---:|---:|---:|---:|
| Shells | 14,262 | 2.4156 | 1.7022 | 1.2254 | 92.62% | 92.50% |
| TBI conversion | 14,962 | 2.3975 | 1.7525 | 1.4141 | 92.96% | 92.50% |

Separate three-mode sensitivity runs changed only the six vertical elastic links per lintel. The area controls their axial stiffness. The inertia parameter enters their bending and torsional stiffness. All trials used fresh domains and the same model data.

| Link area (m²) | Link inertia parameter (m⁴) | T1 (s) |
|---:|---:|---:|
| 10 | 10 | 2.39745 |
| 0.1 | 10 | 2.42246 |
| 10 | 0.1 | 2.39760 |
| 0.1 | 0.1 | 2.42265 |

Reducing area alone reversed the sign of the T1 difference from the shell case. Changing inertia alone had little effect. The axial restraint of the links is a plausible contributor. These perturbations isolate sensitivity only. They do not identify a calibrated link stiffness. No link property was changed in the implementation.

## Coupling beam review

The result includes the model and configuration SHA-256 hashes and the geometric input identity. The [nonlinear plan](lintel_beam_hinge.py.md) requires those hashes to match. Its §5.5 earthquake stress screen uses the directional CQC envelope over the gross section. The modal result lacks the factored design combination required for steel sizing. The concrete strength is the grade in the model.

The result also stores `jamb_connection`, the wall-link formulation, and `damper_hosts`, the steel braces left out of a damped layout. The nonlinear stage rejects a result that does not match. See [damper hosts](damper_hosts.py.md).

## Size and concrete of the coupling beams

`lintel_geometry` reads span, depth, thickness and concrete strength from the shells of the model. Earlier versions wrote a fixed thickness of 0.6 m and a fixed concrete strength of 55.8 MPa, the mean strength of M45, into every result. A model with another thickness then stopped with a size mismatch, and the saved strength did not belong to the grade of the model. A value that differs between the beams is left out, and beams of two concrete grades are refused.
