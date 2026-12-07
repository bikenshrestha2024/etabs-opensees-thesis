# Review case `RV-<STAGE>-NNN`

| Field | Entry |
| --- | --- |
| Severity | `P0` / `P1` / `P2` |
| Issue status | `OPEN_BLOCKER` / `OPEN_HIGH` / `INVESTIGATE` / `CLOSED_VERIFIED` |
| Review date and reviewer | YYYY-MM-DD · TBD |
| Scope and affected workflow | Name the workflow and whether the finding concerns software, engineering, or both. |
| Related work | Link the issue, PR, or related review. |

Use the numbered sections in the review record and link to files in the existing local case directories. Use the GitHub form for an RTFC request and link this completed record for the resulting evidence and decision. [Local case layout](../README.md#required-nested-folder-structure-for-each-local-case) · [RTFC issue form](../../.github/ISSUE_TEMPLATE/engineering_rtfc.yml)

## 00 Issue and problem statement

Record the observed symptom, expected response, and shortest reproducible steps. Identify the baseline and where the symptom appears in the log, output, or GUI.

## 01 Source/input manifest

| Identity | Baseline | Rerun or comparison |
| --- | --- | --- |
| Git commit and active entry point | | |
| Owning export, run ID, manifest reference and run timestamp | | |
| EDB, source workbook and generated model SHA-256, adopted worksheet cells | | |
| Export and configuration fingerprints, ground-motion file hashes where applicable | | |
| Model variant, limit state, case, load purpose, support set and record orientation | | |
| ETABS and OpenSeesPy versions, OS, units and sign conventions | | |

Record unavailable identities as `UNAVAILABLE`. For gravity, distinguish the full `1.0D + 1.0L` comparison from the NBC 105:2025 §5.2 Table 5-1 seismic-weight basis. Identify the 32 physical foundation supports and the 44 wall mesh points separately when they are relevant. [Provenance rules](../../engineering/rules/PROVENANCE.md) · [Physical model contract](../../engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md)

## 02 Native ETABS

Record the native case, relevant joint, area or frame IDs, restraints, comparable response data, units and signs. Reference the run and source evidence in the artifact table below.

## 03 OpenSees

Record the matching case, model build and element or node map, solver settings, run status, and last accepted step or time where relevant. Retain partial or failed outputs with their recorded status.

| Artifact | Producer and run ID | Path relative to owning run or redacted evidence reference | SHA-256 | State |
| --- | --- | --- | --- | --- |
| Input manifest or configuration | | | | |
| Logs and raw results | | | | |
| Workbook, comparison table or figure | | | | |

## 04 Comparison tables

| Metric | Case | Location | ETABS | OpenSees | Unit | Delta | Difference (%) | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| | | | | | | | | | |

Record the delta convention, percentage denominator, and tolerance. Use `MISSING` for an unavailable response and reserve zero for an observed zero.

## 05 Plots

Link the figures and source data. Record common coordinates, axis units and the response basis, including whether the figure shows a CQC envelope or a signed history.

## 06 Engineering judgement

Separate the observation, hypothesis, test, confirmed cause and implication. Record the governing clause, edition, assumptions, and permitted thesis use. [Governing code and supplementary sources](../../KNOWLEDGE_BASE/06_COORDINATED_RUNBOOK/NBC105_GOVERNING_CODE_MATRIX.md)

## 07 Corrective actions

Link the change and before/after commits or source hashes. Identify affected readers and writers and record how the original evidence can be recovered.

## 08 Tests and acceptance

| Verification | Result | Exact command or native run ID | Evidence reference |
| --- | --- | --- | --- |
| Software tests and CI | `NOT RUN` | | |
| Native ETABS rerun | `NOT RUN` | | |
| Native OpenSees rerun | `NOT RUN` | | |

| Engineering gate | Result | Evidence reference |
| --- | --- | --- |
| `SOURCE_CHECKED` | `NOT_VERIFIED` | |
| `NUMERICALLY_CONVERGED` | `NOT_VERIFIED` | |
| `ETABS_OPENSEES_MATCHED` | `NOT_VERIFIED` | |
| `EXPERIMENT_VALIDATED` | `NOT_VERIFIED` | |
| `CODE_ACCEPTED` | `NOT_VERIFIED` | |

Record the evidence for each gate independently. A software review can close the reported software defect while engineering gates remain `NOT_VERIFIED`. [Engineering gates](../../engineering/rules/ENGINEERING_GATES.md) · [PR verification template](../../.github/pull_request_template.md)

## 09 Signoff and decision

Record the decision and its scope, reviewer and date, linked evidence, and owner of each open action. Use `OPEN`, `NOT FOR DESIGN`, `CONDITIONALLY_REVIEWED`, or `CLOSED_VERIFIED` for the decision as applicable.

## 10 Private evidence

Keep original EDBs, sensitive workbooks, logs and private paths in the local evidence store. Use redacted references in public Git and record approval before sharing any evidence ZIP.
