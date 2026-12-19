# Test-run leftovers

Folders that a test run created and that were then committed by mistake. They are not engineering evidence, and no code, test or launcher reads them. They are kept byte-exact so the history is easy to follow. Do not use them as inputs. [Repository archive index](../README.md)

| Archived folder | Original path | Created by | Committed in | Files | Move manifest |
|---|---|---|---|---|---|
| [20261216_wall_mesh_fixture_iazu4s8z](20261216_wall_mesh_fixture_iazu4s8z/) | `tests/wall_mesh_fixture_iazu4s8z/` | `tests/test_wall_mesh_refinement_option.py` (its `tempfile.TemporaryDirectory(dir=ROOT/'tests', prefix='wall_mesh_fixture_')`) | `1300e3d` (2026-12-16) | 1236 (16 MB) | [20261216_wall_mesh_fixture_iazu4s8z_MOVE_MANIFEST.csv](20261216_wall_mesh_fixture_iazu4s8z_MOVE_MANIFEST.csv) |

## 20261216_wall_mesh_fixture_iazu4s8z
- **What it is.** A complete model export written by the wall-mesh refinement test: model data and config JSON, gravity and weight audit CSVs, generated OpenSees model scripts, and a full copy of the runtime (`OpenSees_Runtime_V118/`, including a duplicate of `components/`). The test normally deletes this temporary folder; this one was left behind and committed.
- **Why it moved.** Phase 3 de-duplication (2026-12-19), decided by the user: archive, do not delete. Its runtime copy duplicated the active `components/` code, and repository audits scanned it as if it were active code.
- **How it moved.** `git mv` at base `a7b275c`. Every file is a pure rename (0 insertions, 0 deletions). The manifest lists each original path, archived path, Git blob SHA and mode. Check any file with `git hash-object <archived_path>`.
- **Guard.** `.gitignore` now excludes `tests/wall_mesh_fixture_*/`, so a leftover from a later run cannot be committed again.
- **Effect on the literature-code map.** `docs/validation/LITERATURE_CODE_MAP.csv` counted this copy's files as tests citing papers (430 entries in `citing_test_files`). After the move, those entries are gone and no other column changed. 38 references had only these entries, so they have no real test: R02, L007, L029, L047, L074, L076, L091, L093, L105, L107-L115, L119, L120, L123-L128, L131-L133, L141-L144, L149, L151, L153, L159, L160.
- **Status.** Provenance only. Nothing in it is `ETABS_OPENSEES_MATCHED` or `CODE_ACCEPTED`.
