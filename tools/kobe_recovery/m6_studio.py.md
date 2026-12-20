# Generate the two review projects

A verified selected schedule updates the M6-only material assignments on the derived case. Check tags, nodes, parameters, project digests and the 25 floor constraints in both serializations. Each project points to one shared results page. The installed edition accepts an open argument. Portable Studio uses its file dialog. The solver source of record is the Python assembly, including confined materials and local gravity transfers.

From the prepared One_Metre directory, run `python -B m6_studio.py` for the original trial. Use `python -B m6_studio.py --shared` or `python -B m6_studio.py --peak` for the corresponding shared-node geometry. Each command creates the installed `.ospj` and portable `.osmodel` editions below the chosen trial's `Layouts/M6/09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio` folder and records their paths and hashes in that trial's Studio.json.

The two revised choices use their own modal, sizing and Maxwell evidence. PeakPair also requires `Wall_Fit.json` and records its SHA-256 and `COMPRESSION_PEAK_FIT` in Studio.json. This diagnostic checks an alternate concrete law against compression peaks. Its cyclic performance and engineering acceptance remain open. Studio displays model geometry and damper placement. The wall material law comes from the linked OpenSeesPy run.

Both editions link the selected trial's progress page. The companion adds links to the joint review, the SharedPair-only corner study and the other trial pages that exist at publication. PeakPair member end forces use the separate PeakPair evidence directory. The pages warn about FSAM residual changes during cracking in the original and shared runs. See the [display guide](m6_live.py.md) and [fixture tests](../../tests/test_m6_peak_reporting.py).

See [M6 workflow](M6.md) for reproduction instructions and limitations.
