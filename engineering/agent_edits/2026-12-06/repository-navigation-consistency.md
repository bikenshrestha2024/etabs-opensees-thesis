# Repository navigation and Windows checkout

Edited with OpenAI Codex on local branch `cleanup/workflow-consistency`. The exact model identifier was unavailable. The checkout was based on `1ab751ad3e3b0c9103f9fdfd1da7a5fdcca76ef2`, the GitHub main commit verified at the start. A later comparison through `cdd1c46f3df16a1febac1652d021088388e99818` found no overlapping changed paths.

The existing workflow migration already provided 34 consecutive launcher numbers, stable operation IDs and a historical rename map. The current program index now supplies the only numbered table. The launcher README links to it, while the strict navigation audit checks each guide against the reference in its launcher's module docstring. The root README puts the workbench and program index first and uses current display numbers for nonlinear triage, paired spectra and Soil C/D targets.

Three literature tests now compare repository-relative paths in POSIX form so their provenance checks work on Windows. The V156 archive fixture is exempt from Git line-ending conversion because the preset checks the raw SHA-256. A fresh checkout of the fixture with `core.autocrlf=true` reproduced Git blob `7f2b8a27123def0ee69eaf1a770d31f38b38a3a0` and SHA-256 `e2afded883d157f522520990cfd9530660b886bac86a84c54ddb93f68d08aebb`.

The repository read-first contract applies. It specifies 32 physical foundation supports and 44 shear-wall mesh points, the full 1.0D + 1.0L gravity comparison, and separate NBC 105:2025 Table 5-1 seismic weight. This edit verifies software navigation and a historical fixture's identity. Native project-model equivalence and full-building nonlinear acceptance remain open.

## Verification

The two navigation regressions failed on the original audit and passed with the revised audit. The focused Windows run covered navigation, the compatibility dispatcher, the archive checksum and the failing nodes from the first full run. It recorded 55 passes, 3 skips and 39 passing subtests. The retired command `python tools/run_workflow.py 38_DIRECT_EXISTING_NLTHA.py --help` reached the live launcher 31 argument parser.

The final Windows Python 3.12 suite ran with `THESIS_STRICT_OPTIONAL_IMPORTS=1` and pytest arguments `-q -rfE --tb=short -p no:cacheprovider`. It recorded 3,866 passes, 80 skips, 2,604 passing subtests and one Python `load_module()` deprecation warning. The test process resolved its temporary path using Windows filesystem casing and used an equivalent Git configuration encoding verified against the inherited settings. These runner adjustments addressed case differences in temporary paths and empty Git environment values lost during environment restoration on Windows.
