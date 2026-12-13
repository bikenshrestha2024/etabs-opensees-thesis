# Coupling-beam probe: shell lintel versus beam with rigid links (20261213)
Model: Claude Sonnet 5.5 (session label)
Branch: claude/ml-surrogate-nltha-20261213
Files: components/nonlinear_time_history/coupling_beam_probe.py, docs/source/components/nonlinear_time_history/coupling_beam_probe.py.md, tests/test_coupling_beam_probe_20261213.py, components/nonlinear_time_history/README.md (38 modules).
Evidence: 2 new tests pass. dispBeamColumn tip deflection unchanged (4.72e-5 m) when the aggregated shear stiffness changes 100-fold; ElasticTimoshenkoBeam matches the analytic 6.62e-5 m. Storey-1 wall line y = 6 m, elastic, coarse and refined mesh.
Limits: no reinforcement, hinge or capacity; one storey; not the lintel model for the building; assembly.py, the readiness flags and the 200-panel lintels are unchanged. Naish 0.15 EcIg is outside its tested ln/h range; lintel reinforcement type still unknown.
