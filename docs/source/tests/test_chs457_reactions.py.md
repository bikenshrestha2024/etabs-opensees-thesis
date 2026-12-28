# NET60 support projection tests

[Tests](../../../tests/test_chs457_reactions.py) · [Method](../../validation/CHS457_REACTIONS.md)

Run `python -m pytest -q tests/test_chs457_reactions.py`. These tests invert both cut axes, check moment transport, detect duplicated direct base loads and cancelling support errors, and reconcile each published balance row against the matched layout. No solver is started.
