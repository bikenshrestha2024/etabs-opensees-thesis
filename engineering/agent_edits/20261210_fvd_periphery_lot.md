# 2026-12-10 FVD periphery lot (lot 4)

Model: UNKNOWN. Request: convert the conventional-outrigger braces connecting the periphery to FVD.

Ruling: built as a separate optional lot, `lot4_fvd_periphery.json`, so lot 2 (FVD on CO only) and its tests stay as decided.
Scope read as CO diagonals plus the 36 BT belt-truss periphery braces; the 56 cap-truss braces (CT) stay elastic.
Why separate: L172 (Morales-Beltran 2018) reports a fixed outrigger below a damped one reduces damping, so lot 2 vs lot 4 is the evidence.
Sizing: no K, Cd or alpha written for BT; the Tan 2014 screen covers core-outrigger diagonals. Lot is inactive, weight_reviewed False,
readiness reports missing inputs. Not engineering acceptance; native NLTHA still PENDING.
Change: `build_periphery_fvd_lot`, `PERIPHERY_LOT`, optional fourth file in `write_lot_scenarios`; 3 tests added.

## Follow-up: BT screening (same day)
Model: UNKNOWN. Added `series_optimum_cd`, `screen_bt_periphery`, `apply_screening_to_periphery_lot` and
`FVD_PERIPHERY_SCREENING.json`; lot 4 now carries K, Cd, alpha on all 56 members (CO from the lot 2 Tan screen, BT local).
Ruling: no registered paper sizes belt-truss dampers, so BT uses Cd = kb/omega (rigid-support upper bound), K = rho*Cd per L158 Eq. 15.
Result: BT Cd 183,227 kN s/m, K 316,030 kN/m (all 36 braces one section). Still inactive, weight_reviewed False; native NLTHA PENDING.
Risk if wrong: BT Cd is too stiff a damper for flexible supports; the native modal run must retune it.
