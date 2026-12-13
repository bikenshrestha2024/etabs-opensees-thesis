# native_reference_select.py

[REF docs/source/components/gravity/native_edges.py.md]

Finds an existing direct ETABS 1.DL+LL extraction (`etabs_gravity.json`, schema ETABS_GRAVITY_DIRECT_V1, written by `gravity_etabs_direct`) and re-labels it as `ETABS_NATIVE_FULL_GRAVITY.json` for the wall-edge solver. It creates no ETABS number.

| Function | Purpose |
|---|---|
| `derive_reference(extraction, sha)` | map source EDB path/SHA256 and the identical-bytes working-copy status onto the reference fields; refuse on any failed identity or completeness condition |
| `find_candidates(project)` | extractions under `02_GRAVITY`, newest first |
| `select_and_write(project, sha)` | write the newest valid one into `02_MODEL/SLAB_LOAD_PATH/VERIFIED_NATIVE_WALL_EDGE/01_INPUTS`, after the solver's own `_native_reference` gate; never overwrites |

Refuses when ETABS was solved in the original EDB (`SAME_EDB_PATH`), when the case is not exactly Dead 1.0 + Live 1.0, or when the EDB on disk no longer matches. It does not create the three `MESH_xx_Verified_Edge_Input.zip` archives, which need their own verification. Limitations: depends on the ETABS extraction having been run on your machine; not engineering acceptance.
