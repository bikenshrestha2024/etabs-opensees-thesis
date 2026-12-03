# 2026-12-03 L004 Table 5, Shegay Table 5 in code, Ji TSW2 note

Model: UNKNOWN (not observed).

Changed
- L004 Table 5 (M6 at 15 percent, M7 at 30 percent: x0 and C for alpha 1.0-0.2) and the Fig. 21 control maxima registered from the rendered page 403; accessors `table5_C`, `table5_x0_mm`, `fig21_control`; register units m/s and mm/s added; register CSV regenerated; tests: Eq. 4 matches alpha=1.0 within 2 percent, Eq. 5 the others within 6 percent.
- `rq_kernel`, `gpr_posterior`, `reported_gpr_fit` (Eqs. 10, 14, 15; register keys chalarca2022.gpr.n_training, R2, max_residual).
- `wall_deformation_capacity.shegay_prediction_accuracy` and `expected_experimental_kd` read Shegay Table 5 from the register.

Findings
- Table 5 was not ambiguous on the rendered page; the earlier scan text was.
- Ji TSW2 c is not derivable (compressive strain and bar layout not printed): documented, not computed.

Not done
- The trained L004 Gaussian-process models: the kernel (rational quadratic, Eq. 10) and Eqs. 14-15 are implemented with tests and the fit statistics registered, but the trained hyper-parameters and the 2880 training points are in the authors' Appendix link, not available here.
