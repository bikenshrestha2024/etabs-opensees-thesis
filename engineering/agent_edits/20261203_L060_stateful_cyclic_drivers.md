# 2026-12-03 L060 stateful steel and concrete cyclic drivers

Model: UNKNOWN (not observed).

Changed
- New `steel_cyclic_driver_chang_mander_1994.py` (Rules 1-10, Fig. 2-16 flow, degradation) and `concrete_cyclic_driver_chang_mander_1994.py` (Rules 1-15, Figs. 3-31 to 3-33), each with explicit rule_1/rule_2 (concrete also rule_5/rule_6), docs pages, README entries, tests.

Findings
- First concrete draft mixed sign conventions and failed all tests; rewritten in the rule module's compression-positive convention.
- Several test expectations were wrong (spalling at 0.0072 and cracking at 0.00356 limit the strain ranges; a tension reversal without compression memory correctly takes the zero-stress rule 13).

Not done
- Comparison with the report figures; reversals the report does not define raise NotImplementedError.
- Column secant/regula-falsi loop and moment-curvature (Sec. 4.2-4.3), L004 Table 5/GPR, Ji TSW2, Shegay Table 5 use in code.
