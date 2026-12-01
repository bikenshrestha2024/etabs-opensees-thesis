# tests/test_cross_module_fingerprint_equivalence.py — source guide

**What/when:** regression for the no-deepcopy clone fingerprint and single-traversal node walk in `tools/audit_cross_module_consistency.py`; runs in the headless suite.

**Why/how:** compares `_function_fingerprint` with the retained `_normalized_function` reference on a synthetic module (identical bodies with differing docstrings, a decorated copy, an async copy, nested and method definitions, a docstring-only function and a sub-25-node function), checks that `_walk_with_sizes` equals `ast.walk` order and per-node subtree counts, that the input tree is not mutated, that `_symbol_scope` is unchanged when handed a precomputed walk, and that `scan_consistency` reports the reference fingerprint for a two-file clone. No timing assertions.

**Where:** `tests/test_cross_module_fingerprint_equivalence.py`.

**Run:** `python -m pytest -q -p no:cacheprovider tests/test_cross_module_fingerprint_equivalence.py`.

**Status:** audit-tool regression only; not engineering validation.
