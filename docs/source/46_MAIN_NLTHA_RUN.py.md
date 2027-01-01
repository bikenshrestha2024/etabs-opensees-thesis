# 46_MAIN_NLTHA_RUN.py

[`46_MAIN_NLTHA_RUN.py`](../../46_MAIN_NLTHA_RUN.py) is the numbered launcher of the run form. It looks for the folder of the saved runs beside the project and in the usual Documents folder, then calls [`trial_runs.main`](components/ui/trial_runs.py.md). `--list` prints the runs without a window.

It starts the form with `--replace`, so the forms of earlier starts close and one window is left. The queue, the runs and the publisher go on.

`46 MAIN NLTHA RUN.cmd` starts it without a black window. `Live NLTHA trials.cmd` calls that file, so the settings stand in one place.

Guide: [MAIN_NLTHA_RUN.md](../programs/MAIN_NLTHA_RUN.md). Tests: [test_main_nltha_run.py](../../tests/test_main_nltha_run.py).
