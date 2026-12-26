# M1 brace comparison tests

[Tests](../../../tests/test_chs406_isolation.py) · [Implementation](../../../components/nbc105/chs406_isolation.py) · [Validation](../../validation/CHS406_ISOLATION.md)

Run `python -m pytest tests/test_chs406_isolation.py -q`. The synthetic checks recover a known two-factor interaction once and reject unequal periods or eccentricity signs. The signed forces at the two reference cases are verified during the actual replay.
