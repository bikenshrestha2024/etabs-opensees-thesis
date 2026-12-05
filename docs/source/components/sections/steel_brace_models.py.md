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

### L053 full read (2026-12-05): relations printed in PEER 2008/08
- `uriz_fatigue_parameters(component)`: Coffin-Manson E0 and m of Sec. 5.4 / Table 6.16 (wide flange -0.458/0.191; HSS brace with reinforced net section -0.5/0.095; unreinforced net section -0.458/0.091; BRB from one test -0.458/0.12; Brown-Kunnath rebar -0.43/0.081). Constant values: the KL/r, w/t, E/Fy formula is L090 (Karamanci-Lignos), not this report.
- `coffin_manson_cycles_to_failure`, `uriz_miner_damage`: Eqs. 5.5 to 5.8 (strain range peak to peak, half cycles weigh 1/2, as Appendix A). Cycle extraction (modified rainflow, Sec. 5.3.3) is not reimplemented; OpenSees `Fatigue` does it.
- `brb_cycles_to_failure_cumulative(mu)`: capacity/(4(mu-1)), capacity 300 dby (Sec. 5.4). Cumulative plastic travel itself is `devices.brb_cumulative_plastic_ductility` (reused, reproduces Tables 6.9 and 6.11).
- `normalized_section_damage` (Eq. 8.1), `von_mises_web_shear_yield` (Eq. 6.1), `aisc1993_critical_stress` (Eq. 7.1), `sdof_buckling_brace` (Eqs. 7.2-7.4), `edp_exceedance_probability` (Eq. 7.7), `fema_sac_factor` and `fema_sac_confidence` (Eqs. 3.1-3.6).
- Paper-internal discrepancies are registered under `uriz2008.discrepancy.*` (e.g. eps0 0.190 vs 0.191, Table 7.2 Fcr at kl/r 120, Table 3.9 phi column).

Applicability: the report concerns US conventional HSS braces and Nippon Steel unbonded BRBs in low/mid-rise steel frames. For this RC core-outrigger thesis only the BRB items (truss + Menegotto-Pinto modelling, eps0 0.12 / m -0.458 from a single test, 70 percent yield length) are relevant, and only as reference; nothing is applied to the building model.

## Status
Available as options and tested natively on a pin-ended HSS test member (buckles near the Euler load, yields in tension,
loses strength after buckling). The building model still uses corotTruss Steel01 (register row S01). The fatigue fit has
R2 0.49: an indicator, not a limit. Nothing here is engineering acceptance. Select an option in the source-purity ledger with
`source_purity.assess(..., brace_option=...)`.
