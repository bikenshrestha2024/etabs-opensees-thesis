# M5 paired mechanical assignments

Run from the main repository with the Study40 frames, Study46 Pair and staged A/B exports present.

```powershell
& D:/condaenvs/etabs_env312/python.exe -u -B -X utf8 ../outputs/Study46/Bindings/bind46.py
```

The offline checker builds one common native Tables directory. On replay each existing file must match exactly. Changes.csv gives the sparse patch and Summary.csv binds the results to two separately checked exports. The compact archive can omit Tables when the original project inputs remain available. Table reconstruction uses the original Study40 section order and the exact receiver widths and segment inventories in Study46/Pair/Receivers.csv. The revised matched IDs retain every longitudinal bar coordinate, area, link parameter and depth. The original witness and Trial F IDs remain historical.

Checks include frame object, ordered nodes, segment identity, width, depth, native torsion selection and all section commands. The original Study40 map fails on the widened geometry as expected. The unmodified Study40 engine recognizes only earlier schedule names. The separate BuildPair/EA/A and B engines resolve that restriction using their own verified common_sections.py and match the corresponding BuildPair/v1 model and configuration hashes. Each runs in a separate idle Python process and only generates section commands into an in-memory inspector. No OpenSees solver is used.

Both variants widen 248 beam segments and leave 3,052 beam segments and all 450 columns unchanged at their assigned schedules. The separate 1,700 mm column sensitivity is excluded. The 56 widened receivers comprise 40 at 1,375 mm and 16 at 1,400 mm. The original 600 mm wall and header input tables are retained. Model-specific modal demand, wall assignment, nonlinear response and member checks are separate. Identical concrete frame assignments do not imply equal building response.

