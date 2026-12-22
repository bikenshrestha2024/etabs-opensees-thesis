# Unit responses for the outrigger sweep

[Source](../../../../components/model/outrigger_storey_extract.py) · [Sweep](outrigger_storey_sweep.py.md)

Builds the saved M0 case once for a limit state, applies gravity with P-Delta, and saves the response to a unit load along each candidate brace, at each floor and in each of 60 modes. The candidates are copies of the Storey 13 braces at Storeys 3 to 23. The case is read only.

`Unit_Responses.npz` holds the arrays. `Unit_Responses.json` holds the M0 hash, brace list, floors and the file hash. The sweep refuses a changed M0 or a changed array file. One limit state took about 293 s and 225 MB. Replaying the saved modes gave an error below 1.3e-10.
