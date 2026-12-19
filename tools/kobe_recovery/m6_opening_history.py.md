# Check force transfer across the openings

The M6 reversal trials record one row per opening at gravity and every accepted dynamic time in `Opening_Shears.csv`. Filter by object 829 or 474 to compare a specific opening with the nearest accepted steps before and after a rejection. All 100 coincident spring pairs must have equal and opposite vertical forces. The signed force is the global Z resisting force at end J. Slip is UZ at J minus UZ at I. The reversal marker detects a change in the sign of successive nonzero slip increments. It can be sensitive to very small motions. It cannot establish yielding.

Signed work integrates force against slip by trapezoids from the gravity equilibrium. Open histories contain recoverable work. Do not add this quantity to a global balance that already includes the spring.

A free force above the entire applied preload triggers a permanent `Residual_Review.json` and disqualifies automatic completion of that diagnostic. This large-value warning catches numerical outliers such as the isolated storey 7 result. It is a project review flag only. Smaller residuals still require inspection against local actions. No force is clipped, no step is retried because of this flag and the raw solver status remains available.
