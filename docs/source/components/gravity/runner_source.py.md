# components/gravity/runner_source.py

`runner_source(model_script, result_path, support_nodes, applied_kN, nsteps, profile, native_edges=False)` returns the text of the generated gravity runner. Moved out of `gui_and_reports.py` (still importable there as `_runner_source`) so the direct OpenSees path and the verified-edge CLI use it without importing tkinter or the ETABS-comparison GUI. The script reads only the model folder (model script, its input files and SHA-256 fingerprints); it contains no ETABS access. Behaviour is unchanged from the previous in-GUI function.
