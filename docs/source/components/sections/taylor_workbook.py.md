# Reading a Taylor damper workbook

[`read_design`](../../../../components/sections/taylor_workbook.py) returns the SHA-256 of the bytes read, four sizing groups and 40 proposed placements. It opens a local copy in memory without saving it. [Taylor case staging](../../../../components/nonlinear_time_history/taylor_case.py) checks the source model and resolves the physical locations separately. The reader cannot activate devices or run an analysis.

## Which mode to use

| Call | Required inputs |
|---|---|
| `read_design(path)` | Preview incomplete groups and missing IDs. Read the `status` before using any numbers. |
| `read_design(path, require_complete=True)` | All four groups must show `Review`. Both ID columns must be complete. |
| `read_design(path, require_complete=True, resolve_ids=True)` | For exploratory model binding, supply all Storey 13 export IDs. The caller must match every supplied ID and derive missing solver and cap IDs from the checked geometry. The coupled peak force may still be unknown. This yields `Trial only` and requires a subsequent demand check. The lower coefficient bound is mandatory. |

Every supplied ID must be a unique positive integer within its column. Errors in literal inputs, calculations, protected data or saved results raise `ValueError`. Export and solver IDs can be private. Keep the result in the local case.

## Project cells and units

Use a copy of the [published workbook](../../../../excel/verification/damper_design/Taylor_FVD_Design.xlsx). Enter literal project values. Sizing columns C/D are Storey 13 X/Y and E/F are cap 25 X/Y. Amber column G never supplies a default. The reader ignores the independent wall and coupling beam calculations.

| Cells in each sizing column | Meaning |
|---|---|
| 6–8 | Target group force in kN and nominal and upper-case piston speeds in m/s |
| 9–12 | One-sided travel and extra allowance in mm, upper coefficient factor ≥ 1 and count of identical independent parallel units |
| 13–15 | Extender type, optional verified stiffness in kN/m and installed pin distance in mm |
| 16–17 | Peak coupled group force in kN and optional catalog model ID |
| 48–50 | Modulus in MPa, area in mm² and active flexible length in mm when row 14 is empty |
| 52 | Positive lower coefficient factor ≤ 1 |

The `inputs` dictionary records these cell addresses. Each proposed placement preserves its Locations row in `cell`, plus the level, axis, bay, pair, group and IDs from columns G and H. Pair A/B denotes worksheet order. Check the endpoints and slope against the model.

## Calculations and limits

[REF excel/verification/damper_design/README.md T1–T4] The [source register](../../../../excel/verification/damper_design/README.md) records manufacturer editions and file hashes. Taylor Devices, *General Guidelines for Engineers*, T3, Table 4.1 (p. 19) and Eq. 7.1.1 (pp. 40–41) give the coefficient series and force law. For n units, the first listed metric coefficient at least as large as F/(n v^α) supplies each unit, with α = 0.40. Group `Cd`, `Cd_upper` and `Cd_lower` are in kN/(m/s)^α. The largest of nominal, upper and coupled peak group forces divided by n governs each unit. Every unit sees the full one-sided travel plus allowance.

The first qualifying model must meet force and stroke together. An override undergoes the same checks. The force comparison uses the smaller of T1 metric and converted T2 imperial ratings. T3 Table 7.1.1 and Eq. 7.1.6 (pp. 43–44) give device stiffness and series assembly behavior. Group `K` in kN/m is n/(1/Kd + 1/Ke). Model 17210 lacks a listed Kd. The T4 length screen leaves the actual fit, fittings and clearance for review. A shared extender requires a separate mechanical model.

## Template integrity and verification

Sheet fingerprints cover fixed cell coordinates, types, values and formulas in Catalog, Coefficients, Sizing, Review, Locations, Bay plan and Sources. Formatting and the worked example values are excluded. The current Locations and Bay plan use the ETABS grid. The reader also recognizes the two original sheets from `3acc35f` together for archived workbooks and returns their saved labels. A revised template requires an independent formula and source review before updating the fingerprints. A spreadsheet editor that rewrites formulas may trigger a mismatch even for equivalent formulas.

Python recomputes the damper results from verified tables and project inputs. Empty formula caches are allowed. Nonempty caches must agree with the recomputation, with numeric tolerances of 10⁻¹² relative and 10⁻¹⁴ absolute for spreadsheet serialization. Recalculate and save a fresh working copy if Excel retained stale results. The reader provides no supplier approval, physical qualification, native analysis verification or NBC acceptance. See the [regressions](../../tests/test_taylor_workbook.py.md).
