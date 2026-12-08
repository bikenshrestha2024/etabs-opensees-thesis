# V140 short XY regression trial

This archive records an XY trial that ended at **0.010 s** of a **40.94 s** input record. It used elastic walls and illustrative nonlinear RC fibers. The top-level summary embeds the same XY case as the per-orientation summary. [Run summary](Exploratory_Summary.json) · [XY case summary](XY/Case_Summary.json)

| Evidence | Verified from the archive |
| --- | --- |
| Building history | Three finite accepted states including time zero, spaced 0.005 s apart. The absolute roof peaks match the summaries at 0.001123949 mm in X and 0.000446274 mm in Y. |
| Final frame actions | 3,000 finite rows at the terminal clock, with one I-end and one J-end row for each of 1,500 frame tags. Forces and moments use the solver's local axes in kN and kN m. |
| File identity | All four original files match the V140 manifest after restoring the recorded CRLF line endings for checksum comparison. |

[Accepted history](XY/Building_Nonlinear_history.csv) · [Final frame actions](XY/Concurrent_Final_Frame_Actions.csv) · [V140 manifest](../archive/previous_versions/MANIFEST/MANIFEST_V140.json)

The table captures one concurrent terminal state. Temporal envelopes, paired YX results, source-model equivalence and engineering acceptance remain unverified. The original model, input motions and solver configuration are absent from this archive. Keep those inputs and their checksums with future trials so the run can be reproduced. Current Module 27 outputs include the finite final-action snapshot in the recorder index and bind its checksum to the case summary. [Current output guide](../docs/programs/15_BUILDING_NONLINEAR_TRIAL.md#review-a-finished-trial)
