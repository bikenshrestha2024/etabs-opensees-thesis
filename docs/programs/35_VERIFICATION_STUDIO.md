# 35 — OpenSeesPy Verification Studio

Use this optional workflow for the independent B01–B12 benchmarks. The readiness dashboard opens the same Studio through its **OpenSees B01–B12 verification** action. The numbered launcher delegates to the single-file Studio and keeps its interpreter selection and report format. [Studio implementation](../../tools/verification_studio/ETABS_OpenSees_Verification_Studio_ALL_IN_ONE.py)

```powershell
python 35_VERIFICATION_STUDIO.py
python 35_VERIFICATION_STUDIO.py --list-cases
python 35_VERIFICATION_STUDIO.py --self-test
python 35_VERIFICATION_STUDIO.py --run-all --output audit/studio
```

The GUI requires Tk. B01–B11 require OpenSeesPy in the selected interpreter. B12 evaluates the signed velocity power law analytically. The CLI writes per-case JSON and a run summary, metrics CSV, manifest and HTML report. Read each case status and tolerance before reusing its result. For the optional `--compare-32` command, give `--output` a fresh directory so the mapped CSV and prior reports remain intact. [Studio case descriptions](../../tools/verification_studio/README.md)

After a run, use the [02_OPENSEES evidence workflow](../../02_OPENSEES/README.md#import-a-local-studio-run) to publish the private consistency summary in the owning export.

## Literature and evidence

- B01 uses the propped-beam reference for beam B1 under the uniform load in CSI's *Plane Frame with Beam Span Loads — Static Gravity Load Analysis*, Example 01, Table 1-1, Case II. B02–B11 use controlled component models and analytical comparisons or equilibrium checks. [CSI reference, pp. 1-2–1-3](https://www.csicertifications.us/documents/EXAMPLE1_Static_gravity_load_analysis_ETABS.pdf#page=2) · [Benchmark acceptance matrix](../../tools/verification_studio/THESIS_VALIDATION_MATRIX.md)
- For the shell benchmarks, Dvorkin and Bathe (1984) give the four-node shell formulation background. The OpenSees manual supplies the `ShellMITC4` element interface. B04 and B06 check the stated fixture loads and support reactions. [Dvorkin and Bathe, DOI 10.1108/eb023562](https://doi.org/10.1108/eb023562) · [OpenSees ShellMITC4 reference](https://opensees.ist.berkeley.edu/OpenSees/manuals/usermanual/640.htm)
- B12 checks the force-law equation. Native viscous-element response and experimental damper calibration require separate evidence. [OpenSees Viscous material](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/Viscous.html) · [Constantinou and Symans (1992), NCEER-92-0032](https://www.buffalo.edu/mceer/catalog.host.html/content/shared/www/mceer/publications/NCEER-92-0032.detail.html)

Treat the output as independent component evidence for the exact model and metrics run. For source-bound ETABS comparisons and project acceptance, use the [thesis acceptance register](../00_THESIS_ACCEPTANCE_GATES.md).

## 2026-12-06 — mapped support identity validation

The 32-support comparator checks uniqueness using positive integer OpenSees tags, so different text representations of the same tag cannot count as separate supports. Selected ETABS source IDs must be nonblank and unique after trimming whitespace; case and original reported labels are retained. Both Studio variants reject invalid mappings before creating comparison output. The existing single-file fresh-output requirement remains; legacy two-file valid-output behavior is unchanged. No actual source mapping, physical restraints, loads, force values, tolerance or benchmark equation is changed. This still screens user-supplied mappings rather than proving the true project tag set or six-component native equivalence. Regression: `tests/test_verification_studio_dispatch_contract.py`.

The historical V141 slab mesh sweep has its own portable replay command and diagnostics case. [V141 reproducibility checks](../../Reproducibility_Checks_V141/README.md)
