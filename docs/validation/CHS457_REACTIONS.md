# Base reactions and signed wall cuts in the M60 trial

[Each static case](../../REPORTS/STUDIES/CHS457/Recheck/Reactions_Balance.csv) · [Seven layouts](../../REPORTS/STUDIES/CHS457/Recheck/Reactions_Summary.csv) · [Source](../../components/nbc105/chs457_reactions.py) · [Wall design basis](CHS457_RECHECK.md)

The reaction vector is the sum of the forces and moments from the supported structure, including loads applied directly at the base. A section just above a foundation excludes these direct loads. Soil reactions also collect forces from several adjoining panels at wall intersections. Design a pier using its own signed axial force, bending moments and shears. Use the reactions to audit the load path.

## Example under full gravity

In M3 the vertical reactions at all 32 physical foundations total **312,338.991 kN**. The 14 supports belonging to the core carry 124,526.017 kN. Applied gravity on the core base nodes is −865.376 kN. The nine pier cuts just above the base therefore carry **123,660.641 kN** in compression. The direct downward load at core and column base nodes combined is 2,000.053 kN. The foundation reactions already include it. Reapplying this load to the wall would count it twice.

## Independent checks

The reader uses the source gravity vectors, the CHS dead-load corrections, the recorded storey forces and the signed eccentricity. It checks the schedule and file hashes before comparison. Each layout has 34 concurrent records, comprising D + L, factored gravity, 16 ULS and eight SLS static combinations and eight separate IS initial cases. NBC 105:2025 §5.2 Table 5-1 governs seismic weight separately. Only the ESM load records are used to reconstruct the lateral actions. The analysis coefficients themselves are outside this audit.

- **Node by node.** Assemble the recorded element-end actions at every generated base node in the source geometry. Check each component against the recorded reaction plus the signed direct applied load. Only the 32 physical foundations have reaction terms. The maximum discrepancy across all 238 cases is below 4 × 10⁻¹¹ kN and 5 × 10⁻¹² kN m.
- **Combined wall base.** For each of six X and three Y bottom cuts, include the RC, plate and corner terms once. Rotate to global axes and shift every moment by r × F to the original model origin. Compare with the independently transported core reactions plus direct base loads. The largest difference is below 9 × 10⁻¹¹ kN and 1 × 10⁻⁹ kN m. This checks combined transfer. Intersecting piers do not each own the full reaction at a shared joint.
- **Whole tower.** The largest absolute component of the applied force plus reactions is 0.000172 kN after rounding. On the original geometry, moments from a second-order analysis need not sum to zero on undeformed lever arms. The CSV preserves the original applied, reaction and assembled internal vectors separately. The first two together differ from the assembled internal moment by at most 0.01983 kN m. This checks recorder and assembly consistency. It does not independently establish the accuracy of the geometric stiffness or predict displaced moment equilibrium.

The software stops above 10⁻⁶ per base-node component, 10⁻⁵ per combined cut component, 0.001 kN global force or 0.1 kN m assembled moment. These numerical consistency limits use kN and kN m. They confer no code acceptance.

The two preload snapshots have no corresponding signed support CSV. MRSM support results are combined magnitudes. Adding their absolute maxima cannot recover a simultaneous reaction state. Use [signed modal summation before CQC](../../REPORTS/STUDIES/CHS457/Recheck/Modes_Audit.csv) for MRSM cut recovery. This check only concerns the current NET60 model. It leaves the separate [ETABS point-reaction comparison](20261122_REBUILT_ELASTIC_768KN_RESIDUAL_AUDIT.md) unresolved.
