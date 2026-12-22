# 10 — Gravity equilibrium and reactions

**Current launcher:** [`17_GRAVITY.py`](../../17_GRAVITY.py)  
**Historical command:** `python tools/run_workflow.py 03_GRAVITY.py` (compatibility dispatcher).

## Goal
Gravity equilibrium and reactions. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `17_GRAVITY.py` and run. Alternatively from the repository root invoke `python 17_GRAVITY.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)


## 2026-12-05 — Module 17 follow-up

Primary gravity profile is full 1.0D+1.0L including assigned roof live, separate from NBC 105:2025 Clause 5.2/Table 5-1 seismic weight. Primary foundations are 32, with 44 additional wall mesh points whose physical edge/constraint transfer remains a native verification task; 76/97 restraint cases are diagnostic. The source-bound historical 768.045 kN pointwise residual is unresolved even where global FZ balances. See [residual audit](../validation/20261122_REBUILT_ELASTIC_768KN_RESIDUAL_AUDIT.md). This iteration hardens [index ownership](../source/components/gravity/output_ownership.py.md) and optimizes [saved Fz interface recovery](../source/components/gravity/load_path_formulas.py.md). No solver, source loads, restraint or material changes; native model equivalence not established.

The [6 December static mesh comparison](../validation/20261206_ETABS_OPENSEES_HANDOFF_FINDINGS.md#gravity-load-path-and-mesh-refinement) records the native wall and frame replay, the slab-edge correction and the remaining force residuals. It is evidence for the specific research runs.

### Run the verified wall-edge meshes

Use **Run verified wall-edge gravity meshes** beside the elastic rebuild controls. Gravity automatically selects the project’s verified MESH_04, MESH_08 and MESH_16 archives and common ETABS `1. DL + LL` reference from its verified input folder. If the set is incomplete, the warning lists the exact missing filenames and expected project directory. Select existing reviewed archives and their native reference. A complete three-mesh selection is recovered to the canonical directory before solving; differing existing files are never overwritten. A partial manual selection can still run as a separate comparison. **Choose wall-edge inputs…** in **Verify ETABS and load path** opens the pickers explicitly. Gravity checks the EDB and topology identity before starting.

Under **Saved result basis**, **Automatic: prefer verified wall edge** opens the first available verified mesh in MESH_04, MESH_08, MESH_16 order for the physical 32-support `1.0D + 1.0L` case. Select an individual mesh or **Selected model builder** to review a specific setup. The reaction field, saved plots and direct ETABS comparison use that same result. The builder view displays the actual stiffness basis, including `LEGACY_GROSS_SHELL` on older runs. Support setups 76 and 97 remain available in the builder view.

```powershell
python 17_GRAVITY.py --verified-edge-input "<MESH_04 archive>" --verified-edge-input "<MESH_08 archive>" --verified-edge-input "<MESH_16 archive>" --etabs-reference "<ETABS gravity reference JSON>" --output-root "<case gravity run folder>"
```

The command defaults to one gravity increment and accepts `--steps` for an increment check. Each mesh runs in a fresh solver process and keeps its own model and case hashes. The output includes the joint-by-joint comparison, recovered actions and batch summary. [Verified native wall-edge inputs and outputs](../source/components/gravity/native_edges.py.md)

### Find gravity outputs

- `01_ETABS_EXPORT/03_LOADS` contains the categorized source load ledger. `01_ETABS_EXPORT/05_AUDITS` contains the assignment and weight audits.
- `02_MODEL` owns model rebuilds and per-mesh assembly ledgers. A matching storey CSV does not establish identical model configurations.
- `02_GRAVITY/RUNS/<model>` owns the solved results, comparisons and uploads for that builder. `02_GRAVITY/RUNS/VERIFIED_NATIVE_WALL_EDGE` owns the verified mesh reruns and their batch comparison.
- `00_INDEXES/LATEST_GRAVITY_UPLOAD.txt` in each gravity workspace points to the current evidence ZIP. Repeated exports reuse a checked package unless the material evidence changes. The pointer is updated after the folder and ZIP publish successfully. Processing sidecars remain with the original cases. [Gravity evidence output contract](../source/components/gravity/comparison_bundle.py.md)
- For existing outputs, the storage audit counts hard-linked paths separately from stored copies. The Windows maintenance command can compact eligible independent duplicates in place and records the allocation saved. [Gravity storage maintenance](../source/tools/compact_gravity_storage.py.md)
- The V141 worked example contains an earlier slab load-path workbook with a 0.30 live-load gravity factor and a global balance summary. Its archive audit records the formula checks and which sheets are missing from the validation note or workbook. [V141 archive audit](../source/tools/audit_v141_worked_example_archive.py.md)

### Add ETABS analysis Excel lots

Use **Add analysis Excel lots…** below the Joint Reactions input. Add one or more original workbooks at a time. The list shows the selected files and the workbook that owns `Joint Reactions`. You can add supporting sheets before that workbook. **Read selected analysis lots** streams only the selected workbooks into a private SQLite reference, with no beam workbooks required. To change workbook sets, use **Clear analysis lots**. Choose either a complete workbook or its split lots. The selector rejects duplicate table ownership when both are selected. [Excel source selection](../source/components/inputs/etabs_excel_selection.py.md)

### Recover reviewed wall-edge inputs without running gravity

Historical private archives may be named `VERIFIED_STATIC_MODEL_INPUTS.zip` rather than the canonical mesh names. Use their original manifests to identify the three meshes. The recovery command also accepts an extracted input directory containing its original manifest and all listed members.

```powershell
python 17_GRAVITY.py --recover-inputs-only --project-root "<owning ETABS export>" --verified-edge-input "<reviewed mesh 04 ZIP or folder>" --verified-edge-input "<reviewed mesh 08 ZIP or folder>" --verified-edge-input "<reviewed mesh 16 ZIP or folder>" --etabs-reference "<native reference JSON>"
```

Recovery checks all file hashes, mesh identities, source topology and the original EDB reference before publishing the three archives and reference locally. It does not build a mesh, reconstruct missing native equations, or certify ETABS equivalence. If the original reviewed inputs cannot be recovered, obtain the source-reviewed static preparation data and repeat the engineering qualification; ordinary gravity evidence ZIPs or formula-only workbooks are not substitutes.

## 2026-12-21 — member forces and wall/slab shell forces from every gravity run

The generated gravity runner now also writes, next to `Gravity_Result_V110.json`:

- `Gravity_<profile>_Member_Actions.csv`, `..._Member_Action_Peaks.csv`, `..._Member_Actions_Index.json`: frame axial,
  shear, torsion and moment at five stations (SFD/BMD), from `components/shared/member_actions.py`;
- `Gravity_<profile>_Shell_Actions.csv`, `..._Shell_Actions_Index.json`: wall and slab resultants Nxx, Nyy, Nxy, Mxx,
  Myy, Mxy, Vxz, Vyz per shell, from `components/shared/shell_actions.py`.

The result JSON lists them in `response_files` (and any failure in `response_output_errors`; a failure there does not
fail the gravity solve). The GUI's Studio link (`gravity_result_files`) registers them, so both OpenSees Studio editions
list them with the run. Frame span loads are applied as equivalent nodal forces at element ends, so stations inside an
element interpolate the end forces. No earthquake load is applied in the `GRAVITY_1.0D_1.0L` profile.
V156 run: `docs/validation/20261221_WALL_STIFFNESS_MESH_TORSION_SENSITIVITY.md`.

## 2026-12-22 — load path, joint transfer and a faster solution

The runner also writes the component tables of
[component_transfer.py](../source/components/shared/component_transfer.py.md): storey cut by element family, diaphragm
transfer, wall piers, coupling beams, braces, floor load path and joint transfer. Two more files follow each load source to
the ground: `Gravity_<profile>_Load_Path_By_Source.csv` (every floor and joint type) and
`Gravity_<profile>_Load_Path_Summary.csv` (slab self-weight, finish, live, … delivered to beams, columns, walls, lintels
and braces, and the base share of columns and walls). The rows add up to the solved state.

Elastic models are solved with one factorisation. Same answer; the V156 run takes 17 s instead of 102 s:
[speed and tolerance](../validation/20261222_LINEAR_SOLVER_SPEED_AND_TOLERANCE.md),
[component results](../validation/20261222_COMPONENT_LOAD_TRANSFER_V156.md).
