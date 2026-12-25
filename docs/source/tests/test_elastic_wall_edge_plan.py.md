# Elastic wall-edge plan tests

[Tests](../../../tests/test_elastic_wall_edge_plan.py) exercise the
[edge plan](../components/model/elastic_wall_edges.py.md) with synthetic
connectivity and a small recording domain. Reject parent substitution,
non-brace changes, missing links and nodes reached only through braces.
Native preload results require the separate [layout checks](../../../tools/kobe_recovery/layout_preload.py.md).

## Exported-size control and coupling check

Retain the geometry and offset checks when testing alternative frame sections.
