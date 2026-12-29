# Study 42 | Separated L5 prerequisites and wider receiver trial

## Selected L5 model

The selected model has 55 mm plate at storeys 1–5, 36 mm at storeys 6–25, and four 1,168 × 1,168 mm receiver beams at storey 13. These commands refer to the original L5 geometry. They never select the wider alternative.

Run from the project repository root in the thesis Python environment. The two commands below inspect inputs and test the gate offline.

```powershell
python -B ../outputs/Study42/Wide/l5_gate.py M6
python -B ../outputs/Study42/Wide/test_gate.py
```

The gate accepts M0–M4 and M6. M5 has its own Study 40 ULS modal and coupling files. Offline verification found 100 header objects per case. The elastic model excludes 20 nominated device hosts in each of M2 and M4 and 40 in M6. The remaining layouts have no dampers. The host weight stays in the source mass.

- An explicit `--launch baseline` requests one gravity, load path and ULS 96-mode sequence. A subsequent `--launch header` requests the separate TBI CQC calculation on that same case. Neither command dispatches time histories. Each stage needs a fresh admission. `--wait-minutes` controls how long to wait for the C36 study and shared admission locks. The default is immediate return when blocked.
- The tool checks the original engine and individual export fingerprints against `l5_inputs.json`. It waits for both C36 receipts and the Studio batch lock release before launch. It verifies the paused dispatcher and independent workers, including the M5 XY process, and takes three samples at 30-second spacing. The gate holds the Trials and Study 42 admission locks through writing its resource receipt. If conditions change, the stage stays unverified.
- Each fresh baseline needs a unique original status receipt, a matching model and configuration, 96 returned modes, at least 90% mass in both horizontal directions and the specified support and gravity profiles. A new coupling file must match all 100 objects, both directions, the same model, the modal checks and the exact omission of device hosts. Unavailable demands remain pending. Review the resulting hash before enabling a new runtime pack.
- Recorded admission and result summaries belong in `Study42/L5/<layout>/Elastic`. The solver-native outputs belong in the same layout's `Cases` tree. Use the same dated project folders as the verified export. The guard checks local source file bytes including line endings. It does not write to the P36 queue.

## Offline width sensitivity

`WideProfiles.csv` summarises the separate W1225R42 exports. The seven layouts use a single revised frame signature. Their receiver tables are byte-identical, so the M5 tables suffice for all seven. The configurations, element data and layout identities remain separate.

Only beam objects 287, 295, 321 and 331 at storey 13 widen to 1,225 × 1,168 mm. The 1,072 mm square core to hoop centrelines, bars and original five concrete fibre patches stay fixed. Each extra 28.5 mm strip is unconfined side concrete. Side clear cover to the hoop becomes 68.5 mm. Top and bottom cover remain 40 mm. All three affected templates retain the original core and steel material definitions.

The weight increment uses the selected 5.35 m clear length per beam. Four increments add 35.607643 kN or 3.629729 t at 20 nodes. The 16 affected frame segments receive updated area, both bending inertias and the rectangular torsion constant. The fibre declaration for these three templates uses the same geometric J as the elastic assembly. The 42 compatibility beam torsion reductions occur elsewhere. All 3,734 remaining RC segments and all 10,400 shell entries are unchanged.

`wide42.py M5` from this directory's script path and the repository working directory assembles and checks the separate alternative without a structural solve. Substitute any M0–M6 layout. The trial permits width exceeding depth only at the four named receivers and checks the actual lower-five plate stack. `prepare_elastic.py` stages a local M5 alternative engine and guard sources. It cannot launch an analysis. No solved demand, system pass, or receiver strength follows from the geometry or fibre tests.
