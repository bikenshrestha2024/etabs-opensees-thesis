# Outrigger storey and FVD review tab

[Source](../../../../components/ui/studio_outrigger_study.py) · [Sweep](../model/outrigger_storey_sweep.py.md) · [Damper review](../sections/fvd_replacement_review.py.md)

Tab 6 of the FVD window. The stage name is `OUTRIGGER_STOREY_STUDY`. The main GUI, Module 37 and the dock of both Studio editions open the same tab.

**Run sweep** starts one background process for the linked M0 to M6 folder and refreshes the table when it ends. **Drift chart** and **Damper review** open the saved files. The table says so when M0 or a damped layout changed after the sweep. Closing the window does not stop a running sweep.
