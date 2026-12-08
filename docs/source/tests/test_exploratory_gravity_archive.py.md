# V144 exploratory gravity archive regression

[`tests/test_exploratory_gravity_archive.py`](../../../tests/test_exploratory_gravity_archive.py) checks the real snapshot, the distinction between the two stored checkpoints, fresh managed output, and refusal to write into the source archive. A changed evidence file produces a failed manifest without validated checkpoints. [Audit guide](../tools/audit_exploratory_gravity_archive.py.md)
