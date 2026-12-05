# Workflow numbering migration verification

The numbering migration landed in [PR #433](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pull/433). The follow-up audit used `1915e757edd7572c165ee7a7c659894a784c48f0` as its comparison point. It repaired the remaining compatibility commands and user-facing navigation links and extended the active repository audit.

| Check | Before numbering migration | Current |
|---|---:|---:|
| Digit-prefixed Python paths at repository root | 56 | 34 |
| Prefixes shared by two or more paths | 21 | 0 |
| Missing numbers between 01 and the highest display number | 6 | 0 |
| Canonical main GUI launchers | 1 | 1 |
| Numbering-baseline paths represented in the migration map | 56 | 56 |
| Displaced root launcher source snapshots | 0 | 54 |
| Broken inline local paths in the program-guide directory at the follow-up baseline | 22 | 0 |

All 34 launchers and their purpose are listed in the [program index](../programs/00_PROGRAM_INDEX.md). The [old-to-new mapping](../00_WORK_ORDER_RENAME_MAP.md) covers the frozen numbering baseline and the earlier startup names. The [repository organization guide](../00_REPOSITORY_ORGANIZATION.md) describes ownership, and the [engineering execution map](00_CANONICAL_RUN_ORDER_AND_NAMING.md) describes prerequisites. Some historical guide filenames still carry their original numbers. Follow the current index to launch a program.

```mermaid
flowchart LR
  Old[Historical command] --> CLI[Compatibility command]
  CLI --> Registry[Workflow registry]
  Registry --> Live[Numbered launcher]
  Live --> Owner[Engineering implementation or GUI]
  Registry --> Readiness[Readiness GUI launcher index]
  Registry --> Audit[Numbering and navigation audit]
```

## Executed checks

| Check | Observed result |
|---|---|
| Active inventory with strict numbering and navigation | 903 Python sources compiled. All 34 canonical paths and guides present. No numbered-root collisions or gaps. |
| Tracked literal reference scan at the pinned baseline | 4,013 of 4,221 tracked paths scanned. Unsupported, oversized and unavailable content was listed by the audit, including 16 workbooks. |
| Archive integrity | All 54 displaced source snapshots matched the original Git objects by SHA-256 at `bb6d72cfd72388b776fc77622bd538b9e3c151d5`. The four earlier startup copies also matched `78b98668e97ad240b9588927e097a13099ec5d56`. |
| Windows Tk startup (Python 3.12.14) | `01_MAIN_GUI.py` and `tools/run_workflow.py RUN_ETABS_TO_OPENSEES.py` reached the native Tk event loop and exited successfully with `OPENSEES_STARTUP_SMOKE=1`. |
| Native FVD/BRB recorder comparison (OpenSeesPy 3.8.0) | Each case produced 1,000 accepted samples. The current launcher on the pinned baseline and the retired filename dispatched on the follow-up branch produced byte-identical FVD and BRB CSV histories. |

```powershell
python tools/audit_active_repository.py --output audit/active_inventory.json --fail-on-missing-canonical --strict-numbering --strict-navigation --tracked-launcher-references
python -m pytest -q tests/test_root_numbering.py tests/test_workflow_registry_migration.py tests/test_workflow_migration_preflight.py tests/verify_active_repository_audit.py tests/test_main_launcher_workflow_layout.py tests/test_main_launcher_short_alias.py tests/test_import01_audit_and_workflow.py tests/test_workflow_evidence_status.py tests/test_read_first_engineering_contract.py tests/test_repository_ci_failure_propagation.py
$env:OPENSEES_STARTUP_SMOKE = '1'
python 01_MAIN_GUI.py
python tools/run_workflow.py RUN_ETABS_TO_OPENSEES.py
```

For the device comparison, run `python 11_NATIVE_DEVICE_BENCHMARK.py --output <empty-baseline-folder>` at the pinned baseline, then `python tools/run_workflow.py 29_NATIVE_DEVICE_BENCHMARK.py --output <empty-follow-up-folder>` at the follow-up revision. Compare the two `FVD_Accepted_History.csv` files and the two `BRB_Accepted_History.csv` files.

| Native recorder output | SHA-256 in both runs |
|---|---|
| FVD accepted history | `468240d20e9827dc2e35e0a566e66d2b003e69121078372e31c46de38ae38f54` |
| BRB accepted history | `512df748809a43e9a9b974babd038d48320ae9f8a2e3a664ff7c519f1b7c3074` |

## Engineering acceptance

The project basis remains 32 physical foundation supports plus 44 shear-wall mesh points, full 1.0D + 1.0L gravity including assigned roof live, and separate NBC 105:2025 §5.2 Table 5-1 seismic mass. The FVD/BRB comparison uses the existing illustrative device inputs and measures recorder equivalence. Full-building ETABS/OpenSees equivalence, floor mass and rotational inertia, the first-step nonlinear failure, calibrated wall and device behavior, and complete M0–M6 histories are unverified by this work. These checks require the source-bound model, export, records and comparison cases. The static inventory also leaves a semantic review queue for dynamically constructed paths and files it could not scan. No end-to-end performance improvement was measured.
