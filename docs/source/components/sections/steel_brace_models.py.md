# components/sections/steel_brace_models.py

[REF L053 Uriz & Mahin (2008), PEER 2008/08] [REF L089 Uriz, Filippou & Mahin (2008)] [REF L090 Karamanci & Lignos (2014)]

Two steel-brace options, each from one source and never mixed inside a brace. All numbers come from
`verified_source_values` (keys `uriz2008.*`, `karamanci2014.*`); units are MPa and ratios.

| Option | What it supplies | What it does not |
|---|---|---|
| `URIZ_MAHIN_PEER_2008_08` | Fibre brace: 2 forceBeamColumn elements (4 if asymmetric buckling), corotational, midspan camber 0.05 to 0.1 percent of length, 10 to 15 layers (5 per flange), 3 integration points; Steel02 shape parameters | Local buckling and fracture. Steel02 shape parameters are the paper's pipe-specimen example, not building values |
| `KARAMANCI_LIGNOS_2014` | Menegotto-Pinto b, R0, cR1, cR2 (rectangular HSS, Table 1 average) and the low-cycle fatigue strain eps0 with exponent m, valid inside KL/r 27 to 85, w/t 4.2 to 30.4, Fy 223 to 532 MPa | Its own element arrangement (not read in full), so it cannot build elements |

## Public functions
- `discretisation(...)`: range-checked Uriz arrangement.
- `steel02_parameters(fy_mpa, e_mpa)`: Steel02 card (Fy and E are project inputs).
- `define_uriz_fiber_brace(ops, ...)`: builds one 2D brace in kN-m with explicit tags and returns the record.
- `menegotto_pinto_parameters()`, `fatigue_parameters(...)`, `fatigue_domain_check(...)`.

## Status
Available as options and tested natively on a pin-ended HSS test member (buckles near the Euler load, yields in tension,
loses strength after buckling). The building model still uses corotTruss Steel01 (register row S01). The fatigue fit has
R2 0.49: an indicator, not a limit. Nothing here is engineering acceptance. Select an option in the source-purity ledger with
`source_purity.assess(..., brace_option=...)`.
