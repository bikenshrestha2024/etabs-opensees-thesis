# Element-force ranking past 2.48 s and recovery behaviour (interim)

- Model: Claude Sonnet 5.5 (session label). Date 2026-12-11. Requested by the user.
- Diagnostic wrapper only (not committed). Appended an interim section to `docs/validation/20261211_BASELINE_FAILED_STEP_LOCALISATION.md`; no runner, material or solver setting changed.
- Result: Newton failed at 2.49, 2.52 and 2.52 to 2.53 s; line search recovered the first two; the third needed bisection to depth 5. Leading lead: wall panels 110469 to 110476 at x = 15 to 16 m, y = 12 m, z = 48 to 63 m. Cause, mechanism and fix NOT established; hypotheses untested.
- Final: the replay completed 2.56 s (TRUNCATED_DIAGNOSTIC, 23 failed attempts, 14 bisections, 11,390 s). 63 % of the top-30 force-change slots at t >= 2.5 s belong to the 100 lintel wall objects. Literature leads for ln/h below 2 listed in the validation note; none read, no value used.
