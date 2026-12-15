# NBC 105:2025 Section 8 integration

Government of Nepal, Second Revision, printed pp. 42–43 (PDF pp. 65–66). Supplied PDF SHA-256 `9136fd6ca119f3536a4843c02516e791b1098e0275fa4c853c495c684c21ea1e`.

| Clause | Desktop review | Evidence for project analysis |
|---|---|---|
| 8.1.1.1 | 3D and linear model, site spectrum compatibility declarations | Model and motion study |
| 8.1.1.2 | §5.2 gravity declaration | Seismic gravity load ledger |
| 8.1.1.3 | P–Delta declaration | Applied initial state and geometric stiffness |
| 8.1.1.4 | Inherent torsion declaration | Location of mass and rigidity |
| 8.1.1.5 | Linear viscous damping ceiling of 5% | Damping model and target modes |
| 8.1.1.6 | Conditional foundation extent and excitation checks | Foundation levels and excitation definition |
| 8.1.2 | §9.3.2 pair count, XY/YX, scaling interval, pair factor and time-step limit | Record acceptance, scaling fit and solver evidence |
| 8.1.3 | Maximum below seven and mean above seven. Exactly seven requires review. | Complete accepted pairs and same-quantity envelopes |
| 8.1.3.1 | §5.5.3 limit for the chosen limit state | Design-level inter-storey drift |
| 8.1.3.2 | Signed elastic member action divided by reviewed ULS Rμ | Member capacity and strength checks |

[Desktop routes](../source/components/ui/nbc105_section8.py.md) were opened in the Windows converter, Tcl Studio and OpenSeesPy Studio. [Regression tests](../../tests/test_nbc105_gui_clause_routing.py) verify launch dispatch, numerical limits, incomplete and exactly-seven suites and signed action.
