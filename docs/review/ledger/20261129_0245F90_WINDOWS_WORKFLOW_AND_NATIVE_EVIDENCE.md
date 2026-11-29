# Windows workflow and native evidence checkpoint

Review baseline `0245f900e71443d34a1670e4128a101e8203e061`. Local verification used the requested Windows conda-forge Python 3.12.14 and OpenSeesPy 3.8.0. Original source files and the earlier local review worktree were preserved.

## Corrections and evidence

| Scope | Correction | Evidence |
| --- | --- | --- |
| Stage 01 | `01.py` and `01_WORKFLOW_START.py` forward to `01_MAIN_GUI.py`. The existing fresh process, startup log and exit status remain canonical. | Both aliases reached the Windows Tk event loop. Subprocess regressions checked delegation and the exact historical archive blobs. |
| Stage 02 | Prefer a matching completed manifest over stale or malformed results, distinguish script-only provenance, and discover Stage 14 canonical filenames and Stage 38 diagnostic output. | Three red-to-green regressions, plus prior export and manifest tests. Structural acceptance still requires independent evidence. |
| Stage 14 and history panels | Open the standalone linear-history panel. Send cancellation to a child even if Stop precedes attachment. Reset the flag for a new batch, and keep the standalone window until cancellation finalizes. Record presentation warnings separately from solver status. | Close-path, process-attachment and both worker regressions. Persistent logs and manifests agree after optional copy or Tk dispatch failures. |
| Native wall probes | Allow a registered Soil C pair to drive a short, explicit research control. Preserve input hashes, the target, scale, and full-record XY/YX requirements. Treat input and dependency failures as blocked and validate saved control durations. | The baseline command stopped before stepping. The corrected ZERO, X, Y and XY controls each accepted one 0.005 s step in a fresh domain for the 40.940 s Kobe source. They used zero damping and assumed literature materials. |
| Provenance | Reuse the existing streaming SHA-256 owner in the wall probe CLI and in the workbench. Pin byte-verified launcher archive and NBC register files to LF. | Identical streamed digest. Five Windows baseline failures arose from checkout CRLF conversion. No bytes in the archived source blobs or normative register changed. |

## Engineering acceptance

| Requirement | Status | Evidence or dependency |
| --- | --- | --- |
| Tracked-source inventory | VERIFIED | 804 active sources at baseline and 806 after the two aliases. Both enumerations found zero syntax errors or missing canonical entries. Static indexing and compilation provide a review queue. |
| Repository-wide semantic review and architecture review | PARTIALLY VERIFIED | This checkpoint covers actual launcher, manifest, history and probe code plus connected callers. Other files retain their earlier evidence and require current-blob semantic inspection. |
| Workbook integrity and integration | PARTIALLY VERIFIED | Read-only openpyxl scanned 67 tracked OOXML workbooks cell by cell. One tracked path is an LFS pointer in the clean checkout. The prior private audit additionally covers 22 workbook paths and 21 unique digests across lots, beam shards and project inputs. Workbook readability and identity alone do not establish model adoption. |
| Gravity vertical equilibrium | VERIFIED | Saved, independently reread ETABS-elastic comparison matched 32 vertical support reactions and reproduced global vertical balance within \(8\times10^{-9}\) kN. |
| Pointwise ETABS-elastic gravity equivalence | FAILED | Maximum absolute residual 768.045 kN, sum absolute residual 10,072.106 kN, RMS 408.712 kN. The 44 additional joints belong to the wall mesh transfer system. Full gravity uses 1.0D + 1.0L. NBC Table 5-1 seismic mass uses its own categories. |
| Native six-component gravity comparison | BLOCKED | The archived OpenSees result lacks support moments. ETABS database display-case readback returned code 1. Qualifying a new result requires a fresh source-matched six-component solve, analytical mesh transfer and common-origin section cuts. |
| Translational mass, rotational inertia, mode shapes, rigid end zones, clear-beam weight and ESM/MRSM equivalence | PARTIALLY VERIFIED | Existing source-specific component and gravity records are available. A full, same-source ETABS/OpenSees equivalence check across these requirements remains open. |
| Native component recorder execution | VERIFIED | Stage 29 produced 1,000 native samples each for the illustrative FVD and BRB. Force orientation, energy sign and device calibration remain unverified. |
| Full-record NLTHA and M0–M6 | NOT VERIFIED | The saved Kobe XY run records 565 accepted steps through 2.620 of 40.940 s and no terminal completion. A failed retry recorded return code −3. Available queries found no nonfinite responses after rollback. Project wall and frame qualification, damping and full XY/YX histories remain open. |
| NBC clause coverage | PARTIALLY VERIFIED | The 1,417-row source register is retained. Its cross-reference audit checked 59 classified links. Model-specific and professional acceptance remains open. [Issued NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) |

On the 47,543,409-byte local model JSON, median tracked peak Python allocation for hashing fell from 47,552,075 bytes to 2,106,594 bytes across five reads each. Median elapsed times were 34.814 and 34.018 ms respectively. The older partial Kobe profile measures native analysis and recovery together, so it cannot apportion iteration cost versus post-failure diagnosis.

PR #284 merged as `c5f22011cbc9385126d4cd75a38561b84f6b347c` after all 13 associated GitHub Actions workflows succeeded. The exact PR tree passed the Windows suite with 2,405 tests, 1,084 subtests and 48 skips.

The follow-up protects Stage 20 source and result files from output replacement, requires the actual Stage 29 solver clock and required force recorder, and reserves Stage 30 holdout samples for error measurement after selecting the converged fit and load-cell sign. The illustrative native device replay produced two material response values for each of the 1,000 accepted samples per device. Stage 30 was verified with deterministic regression data. Laboratory FVD calibration remains open.

The [program index](../../programs/00_PROGRAM_INDEX.md) records the launcher map and migration history. The [ETABS lot audit](../../validation/20261128_ETABS_LOT_CONSISTENCY_AUDIT.md), [beam-force shard audit](../../validation/20261128_ETABS_BEAM_FORCE_SHARDS_AUDIT.md) and [ETABS-elastic gravity residual audit](../../validation/20261122_REBUILT_ELASTIC_768KN_RESIDUAL_AUDIT.md) provide the corresponding engineering context.
