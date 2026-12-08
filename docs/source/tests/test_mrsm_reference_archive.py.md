# V143 archive audit regression

[`tests/test_mrsm_reference_archive.py`](../../../tests/test_mrsm_reference_archive.py) checks read-only inspection of the real archive, the managed output layout and byte-identical figure publication. Synthetic cases confirm that the archived script is never executed and that unreadable images and checksum mismatches leave a failed manifest without a figure copy. [Audit guide](../tools/audit_mrsm_reference_archive.py.md)
