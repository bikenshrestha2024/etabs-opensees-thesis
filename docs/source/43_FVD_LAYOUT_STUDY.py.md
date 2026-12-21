# 43_FVD_LAYOUT_STUDY.py

[`43_FVD_LAYOUT_STUDY.py`](../../43_FVD_LAYOUT_STUDY.py) is the numbered launcher for the damper layout tests. It:

1. reads the common device set with [`fvd_layout_study.device_set`](components/sections/fvd_layout_study.py.md);
2. lists the layouts of every export;
3. builds each export elastic and unloaded with the same `build_complete_model` as the other analyses;
4. screens every layout with [`fvd_layout_screen.screen`](components/sections/fvd_layout_screen.py.md) and ranks
   them;
5. writes inactive override files for the top layouts (or all, or named ones), plus a study file for the
   `fvd_study` ledger, through [`fvd_layout_report.publish`](components/sections/fvd_layout_report.py.md).

`--no-screen` skips steps 3 and 4. Guide: [FVD_LAYOUT_STUDY.md](../programs/FVD_LAYOUT_STUDY.md).
