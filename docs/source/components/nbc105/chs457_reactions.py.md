# Signed NET60 reaction audit

[Method and observed limits](../../../validation/CHS457_REACTIONS.md) · [Code](../../../../components/nbc105/chs457_reactions.py) · [Tests](../../tests/test_chs457_reactions.py.md)

Run `chs457_reactions.build(root, study, study / "Reactions")` with the R84 source root and completed CHS457_NET60 study, after `chs457_walls.build`. It verifies both static ledgers and the raw capture hashes, matches the wall-cut archive, and writes Balance.csv and Summary.csv. It does not execute OpenSees or modify the run inputs. All force and moment vectors refer to the original coordinate frame in kN and kN m. See the linked method for signs, support coverage and limitations.
