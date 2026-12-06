# Compact existing Gravity output on NTFS

[Source](../../../tools/compact_gravity_storage.py)

Run `python -m tools.compact_gravity_storage --root "<project>/02_GRAVITY"` to identify independently stored copies with matching SHA-256. The default command inventories the folder. Add `--apply` on a local Windows NTFS volume to apply file compression to the eligible copies. The operation keeps their existing names, file identities and permissions. It verifies the file hash and discretionary access control list before and after. A copy with no allocation savings is restored to its original compression state.

The command keeps a primary file in each group and only compacts another stored copy if all of its hard links are under the selected `RUNS` folder. Locked, read-only, encrypted and sparse files retain their existing compression state. An apply run records the saved bytes and access failures in `02_GRAVITY/00_INDEXES/Gravity_Storage_Compaction_<timestamp>.jsonl`. The recorded savings measure file allocation. Content-identical files with independent permissions or write behavior remain separately addressable.

Use the [storage audit](audit_output_storage.py.md) to distinguish repeated paths from independently stored files. New Gravity evidence uploads reuse a checked version for unchanged evidence. Storage reports and compression logs stay with the local project.
