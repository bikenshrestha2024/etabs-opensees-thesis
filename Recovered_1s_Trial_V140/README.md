# V140 recovered one-second XY trial

This archive preserves the report recovered after an original reporting exception. The saved history has 201 rows including time zero, with a final clock of 1.000 s. The absolute roof peaks are 4.126368 mm in X and 2.225206 mm in Y. The two summary files agree with those values when recalculated from the CSV. [Recovery report](Recovered_Summary.json) · [XY case summary](XY/Case_Summary.json) · [Saved history](XY/Building_Nonlinear_history.csv) · [Roof plot](XY/Recovered_Roof_History.png)

The PNG matches the V140 SHA-256 exactly. The JSON and CSV match the V140 manifest after reproducing its CRLF line endings. Original archive files remain in their recorded locations. [V140 manifest](../archive/previous_versions/MANIFEST/MANIFEST_V140.json)

The archive contains XY evidence for the requested short trial. Repeating the original recovery requires its configuration and isolated model, which are absent from the archive. The original process termination, full motion, paired YX response, native model equivalence and engineering acceptance remain unverified from these files. Keep the source configuration, isolated model, and original solver logs with future recoveries. Use Module 27 to recover a report into a fresh diagnostics run. [Current recovery and output guide](../docs/programs/15_BUILDING_NONLINEAR_TRIAL.md#recover-a-saved-trial)
