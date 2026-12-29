# Review 40 verification

From the repository root run the following checks. They read the archive without launching OpenSees.

```
python -B docs/validation/20261229_REVIEW40/verify40.py
python -B -m pytest -q tests/test_plate_comparison.py tests/test_step_cuts.py
```

The verifier recalculates the two shear screens and both plate reference ratios at their respective critical signed states in Storeys/SignedPeaks.csv.gz. It also checks the 1,050 floor envelopes, modal coverage, gravity balances, panel equilibrium, two IFC files, workbook caches and file hashes. The underlying saved histories are short windows. Reconstructing new time histories from critical tuples is impossible.

## Inputs and reproducibility

- The archived study scripts record the analysis environment and relative paths under the project's sibling outputs directory. The isolated case scripts need the original Study38 histories, Study39 assemblies, Study40 controls, engine snapshots, support assignments and motions. They are preserved for traceability. Use the standalone launcher from the project copy containing these inputs. A repository-only checkout supports the archived tables.
- floor40.py uses the history parser in ../20261229_REVIEW38/partition.py. The reference at each sampled state is 4|M|/(σtL²) + (N/(σtL))², with σ² = (0.9Fy)² − 3(V/(tL))², consistent N and mm, and Fy = 345 MPa as a study assumption. The whole-pier screen uses 1.3 times the total shear divided by 0.9 × 0.6 × Fy × t × L. No envelope subtraction is used to estimate concurrent forces.
- Frames, Panel and Native describe mapping, linear sensitivity and nonlinear component checks. Header documents an independent coupling-demand input. Its unscaled CQC result excludes gravity and accidental eccentricity. The matched ULS spectrum analysis remains a separate stage.
- Plate40_IFC.zip carries C36R40 and L5R40 for Revit coordination. The uniform U55R39 geometry is in ../20261229_REVIEW39/U55R39_IFC.zip. No native Revit change or detailing approval is represented.
- Office contains the data and report builders. The fixed report tables preserve the evidence available at issue. The Studio reader validates the local input and baseline identities separately. New outputs are written to the isolated study tree. Preserve each run receipt and verify the specific model before appending results to a new report.
