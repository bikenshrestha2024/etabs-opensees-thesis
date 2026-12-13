# Research component baselines and saved results

Run `00_OPEN_RESULTS_GUI.py` or Module 14 to browse results. Select a managed run, its `02_RESULTS` directory, or a historical `Components_*` directory with `Run_Summary.json`. The viewer also opens the two bundled archived runs.

In a complete checkout, run `python Research_Components/01_RUN_COMPONENT_BASELINES.py --no-gui --project PATH` with an existing export folder. Omit `--project` to store the new run under the checkout. The workbench uses its selected export when available. Each batch publishes a manifest, copies of the eight cards, per-component logs, results and a run summary in `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/RESEARCH_COMPONENT_BASELINES/<run-id>/`. Failed or missing worker evidence stays visible alongside completed components. [Module 14 guide](../docs/programs/08_COMPONENT_RESULTS.md)

Use `--output` with a fresh directory to request the legacy layout. An extracted standalone bundle uses its own packaged worker and flat output layout. Both checkout launchers use the canonical repository implementation when run from the full checkout.

The viewer has separate Concrete01, Concrete02, ConcreteCM, Steel02, SteelMPF, FVD, BRB and wall tabs. Each displays response graphs, parameter reports and logs. Excel, CSV, PNG and playback controls use the selected result. OpenSeesPy, NumPy, SciPy, Matplotlib and openpyxl support the component studies. The desktop viewer uses Tk, and GIF export requires Pillow.

The cards retain their research assumptions. M30 denotes nominal cube grade, with an assumed 24 MPa cylinder baseline. Fe500 yield is nominal. The supplied wall card reports its `E_SFI_MVLEM_3D` formulation. Component execution establishes numerical evidence for the specific cards. Experimental calibration, project transfer and engineering acceptance require separate evidence. [Modelling basis](02_MODELLING_BASIS.md)

The historical case matrix has 2,592 planned cases across 81 designs. The legacy ranking command requires a new ranking CSV and reports zero ranked designs from this matrix. Use the source-bound Module 33 workflow for current building comparisons. [Historical plan](study/Case_Matrix.csv) · [Module 33 guide](../docs/programs/27_M0_M6_OUTRIGGER_COMPARISON.md)

The historical checksum register already differed from the checkout before this review. Of 108 entries, 19 matched byte for byte, 68 matched after CRLF normalization, five differed, and 16 archived workbook files were absent. Existing archived outputs remain in place. New workbooks come from a fresh component run. [Historical checksum register](FILE_HASHES.json)
