# Runtime literature register consumer audit

Source: [build_register_consumer_map.py](../../../tools/build_register_consumer_map.py). Related: [verified source values](../components/sections/verified_source_values.py.md).

The audit wraps the register accessor during the existing pytest invocation and records the first eligible caller among six candidate frames. Paths outside the repository, tests, tools and the register itself are excluded. The resulting sorted consumer map is observed test coverage, not proof of native model usage or engineering acceptance. The existing test deselection remains unchanged; this is not a substitute for the full headless suite.

## 2026-12-03 — bounded frame walk

Replace `inspect.stack()[2:8]` (which materializes every stack frame and source context before slicing) with at most six direct caller-frame visits. Preserve the existing filename resolution, path exclusions, first-match attribution, and JSON output ordering. No source-text lookup for stack context and no frame cache. Restore the original register accessor in a `finally` block if the test runner raises.

Regression tests compare real dynamically compiled caller chains against the preceding inspect.stack implementation, including the six-frame boundary and excluded paths. They also check accessor restoration after a simulated pytest interruption. Fresh CI pending. The optimization removes unnecessary stack construction; no measured speedup or native analysis performance is claimed until actual benchmark execution.
