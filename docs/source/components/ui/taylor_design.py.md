# Taylor design dialog

[The dialog](../../../../components/ui/taylor_design.py) opens from the main OpenSees model page and NLTHA inputs. Copy the template, inspect a saved design, choose a coefficient bound and stage a new candidate. Review the external JSON separately. A second explicit action stages a reviewed case from the original clean export. Only the latter can populate the NLTHA builder and story mapping, which clears stale readiness. The dialog performs no ETABS operations.

[Workflow and required evidence](../nonlinear_time_history/taylor_case.py.md)
