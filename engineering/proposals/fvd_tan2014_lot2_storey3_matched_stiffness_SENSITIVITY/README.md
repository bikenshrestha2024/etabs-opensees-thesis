# FVD lot 2, matched-stiffness SENSITIVITY (UNREVIEWED, inactive)

Same Tan 2014 L116 + L158 sizing as `../fvd_tan2014_lot2_storey3/`, but the analytic core EI is scaled by (T_tan/T_model)^2 so the
screening cantilever matches the building periods (X 1.4453 s, Y 2.0388 s) instead of the 4.05 / 6.09 s the as-published core gives.
Analyst sensitivity, not a literature value. Primary lot stays the as-published one (Cd moves -9 % to +18 %, see
`docs/validation/20261211_PERIOD_AND_BRACE_STEEL_LITERATURE_CHECK.md`). Quote expected added damping as about 2-4 %, not 7.6/8.8 %.
Generated with `fvd_lot2_setup.py candidate --match-period X=1.4453 --match-period Y=2.0388` on the MESH_04 model data.
`weight_reviewed` false, no signature, not approved for NLTHA.
