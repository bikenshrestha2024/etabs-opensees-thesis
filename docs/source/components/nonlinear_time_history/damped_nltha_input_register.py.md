# components/nonlinear_time_history/damped_nltha_input_register.py

Minimum literature-based input register for the damped (FVD) outrigger NLTHA: damper law, damping, wall card, solver. Values come only from
`verified_source_values`; missing values (FVD temperature dependence, FVD fatigue limit, boundary-zone length) are `NO_REGISTRY_VALUE`, never filled in.

`lot_capacity_check(lot, Fmax)` gives the velocity at which each candidate's Cd v^alpha reaches the rated force. Applied to the storey-3 Lot-2
linear Tan candidate (Cd 6.6e5 to 7.3e5 kN s/m, alpha 1) with Fmax 2000 kN (Ozkaya 2026) it is 2.7 to 3.0 mm/s: the screen cannot be built as sized.
Research inputs only; not project calibration, capacity design or acceptance. Appears as the "Damped NLTHA inputs" sheet of the main review workbook.
