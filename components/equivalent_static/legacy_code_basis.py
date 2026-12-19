"""V108 compatibility name for the NBC 105:2025 ESM code basis.

[REF docs/source/components/equivalent_static/legacy_code_basis.py.md]

This module used to hold its own copy of the V108 implementation. Phase 3
de-duplication (2026-12-19) replaced it with an alias of
``components.equivalent_static.code_basis`` (V109), the single implementation.
A behaviour comparison over 1255 calls found every shared result identical for
T1 > 0. The one difference: the old copy accepted T1 <= 0; code_basis rejects
it (ValueError). The last commit with the old copy is 6c21df6 (git history).

The name stays because ``components/ui/application.py`` writes
``from NBC105_Analysis_Settings_V108 import ...`` into exported model scripts
(see docs/review/20261209_VERSIONED_PAIRS_DECISION.md). Do not add code here;
change code_basis.
"""
from components.equivalent_static import code_basis as _code_basis

globals().update({name: value for name, value in vars(_code_basis).items()
                  if not name.startswith("_")})
COMPATIBILITY_NAME = "NBC105_Analysis_Settings_V108"
