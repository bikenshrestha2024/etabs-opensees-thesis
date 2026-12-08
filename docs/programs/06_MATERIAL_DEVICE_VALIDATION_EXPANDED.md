# Unified visual material/device workbench

Run `10_MATERIAL_DEVICE_VALIDATION.py` from the full Spyder and conda-forge Python 3.12 checkout. Alongside Concrete01, Steel02, FVD, BRB, Walls, Steps and citations, and Run log, the workbench provides four material panels.

- Concrete02: compression cycling, tensile cracking, unloading; actual source/reference cards.
- ConcreteCM: confined/unconfined material law and specimen profiles (including PEER web values).
- SteelMPF: symmetric/unequal yield and cyclic transition source cards; preserve the distinction between paper Appendix cR1=18.5 and author example .925.
- E-SFI / wall materials: 3D E-SFI numerical patch and measured specimen/source selection, without claiming full core experimental validation.

Each new tab displays source and citation, full parameter JSON, native material commands, runs the existing isolated native parameter study, plots hysteresis plus response history, opens saved outputs, and offers the existing tuning/measurement and animation/GIF tools.

**Run selected** in the four added panels creates a fresh `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/MATERIAL_STUDY_<model>/` case under the selected export or standalone checkout. The case stores the input card, worker log, report and response histories, Excel workbook and plot in their standard folders. Use **Open saved result** in that model's tab to reopen the case root, its `02_RESULTS` folder or a historical flat run.

The Full library / calibration tab launches complete 8-model parameter cards and results viewers, the native FVD/BRB recorder benchmark, and Maxwell FVD measured-data fit. Project material approval remains a separate review.

The archived V156 summary records seven numerical examples and a completed E-SFI example. It also records original SFI failure at cyclic step 78 and a synthetic Steel02 fit. Failed wall histories can be viewed with a partial-response label. [V156 integration checks](../../Verification_V156/Integration_Checks.json)

This addition extends the GUI, not the actual physical validation state. Test with `python tests/verify_expanded_workbench_tabs.py`, then manually launch on Windows and run native Concrete02/ConcreteCM/SteelMPF and E-SFI components. See PEER Report 2015/12 and Kolozvari et al. (2023), DOI 10.1016/j.engstruct.2023.116700.
