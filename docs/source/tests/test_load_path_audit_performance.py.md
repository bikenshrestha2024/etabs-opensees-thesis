# Load-path performance regression

Source: [test_load_path_audit_performance.py](../../../tests/test_load_path_audit_performance.py). Checks legacy digest bytes, bounded reads, source changes, load-path counts, signed forces, moments, and separate gravity/seismic factors. Synthetic software regression, not native model acceptance.

Run: `python -m pytest tests/test_load_path_audit_performance.py -q`.

Additional deterministic regression: signed and zero loads, exactly one area conversion per object per invocation, and changed source geometry recomputed in a second invocation. No timing thresholds in CI.
