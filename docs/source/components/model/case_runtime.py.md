# Case code updates

[Source](../../../../components/model/case_runtime.py)

Every assembled case holds its own copy of the analysis code in `OpenSees_Runtime_V118`. The generated model entries import that copy first. A case built last month therefore keeps last month's code, whichever GUI starts the analysis. M0 to M6 stopped at the wall-edge check for this reason in gravity, modal, ESM, MRSM and LTHA.

`outdated_files` compares the Python files under `components` and ignores line endings. `update_case_runtime` moves the old copy to `09_SOFTWARE_DIAGNOSTICS/Superseded_Runtime/<time>` in the same case, packages the active code and confirms that the model data and configuration hashes did not change. If any step fails, the old copy returns to its place.

Module 37, the main GUI's linked forms and both Studio editions ask before opening a stage form on an outdated case. The damped NLTHA form always runs the active code, so it does not ask. From a terminal:

```powershell
python -m components.model.case_runtime "<case folder>" --update
```

Without `--update` the command only reports. It exits with 1 when a case is outdated.

The model data keep the assembly rules of the date they were built. Reassemble the case when an assembly rule changes. Finished results belong to the code that produced them, which the archive preserves.
