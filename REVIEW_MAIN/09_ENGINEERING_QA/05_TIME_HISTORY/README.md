# 05 — Gravity-to-time-history OpenSees transition

**Q. What is the recommended sequence?** In each fresh analysis domain: validated geometric transformations and 3D materials, incremental NBC §5.2 gravity and convergence, check for unintended static EL patterns, `ops.loadConst('-time',0.0)`, `ops.wipeAnalysis()`, new damping/integrator/recorders and new Path/UniformExcitation pairs, then bounded diagnostics and complete XY/YX histories.

**Q. What must not happen?** Do not freeze gravity before convergence; do not invoke `ops.wipe()` when preserving state; do not freeze an unreviewed signed lateral static pattern and additionally drive full ground acceleration; do not call a diagnostic short run a complete code-accepted time history.

**When/where:** Before each LTH/NLTHA case at case boundary; preserve source hash, end of gravity, time-zero active patterns and initial support reactions in the isolated case manifest.

[Adopted review](../../07_TIME_HISTORY/20261113_NBC_GRAVITY_PRELOAD_TO_EQ_TRANSIENT_DECISION.md) · [Detailed signed EL Q&A](../02_PDELTA_INITIAL_STATES/01_SIGNED_EL_VS_GRAVITY_START.md) · [Q&A home](../README.md)

**Status:** existing runner already uses loadConst; native complete-history acceptance still open.

## Wall shear

NBC 105:2025 §9.3.3, printed p. 48, judges the nonlinear time history by storey drift and inelastic deformation and names no wall shear rule. Since 25 December 2026 the project uses the wall shear rule of ACI 318-25 Appendix A (§A.11.3.2.1, p. 630) with the margin of ASCE 7-22 (Eq. 16.4-1, p. 190) as its pass or fail check of the nonlinear runs. All values are in N, mm and MPa ([rule, units and choices](../../../docs/source/components/nonlinear_time_history/aci_wall_shear.py.md)). The 0.62√fck limit of Annex A §5.2, printed p. 77, stays the rule for ESM and MRSM.

M1 with the present sizes does not pass. With the same bars in every wall the mean of six short trials is 1.41 times the allowed shear for all X walls together and 1.67 times for the worst pier. The strength is set by the concrete, so more bars do not help. Weaker coupling beams do not help either. Results and what would make it pass are in the [note on wall shear](../../../docs/validation/20261225_WALL_SHEAR_NLTHA/README.md).

## Coupling beams and the clauses of §9.3

Since the evening of 25 December 2026 the coupling beams are beam elements in every analysis, linear and nonlinear, by decision of the project owner. PEER 2017/06 Table 4-3, printed p. 4-24, and ASCE/SEI 41-23 §7.5.1, printed pp. 130–131, model them this way. [Sources, model and checks](../../../docs/validation/20261225_COUPLING_BEAMS_AS_BEAM_ELEMENTS.md).

The [clause check of 25 December 2026](../../../docs/validation/20261225_COUPLING_BEAM_AND_NLTHA_CLAUSES/README.md) compares the trials with NBC 105:2025 §9.3, printed pp. 45–48, and the coupling beams with Annex A §5.5, printed pp. 78–79. The diagonal bars now carry the axial force too. This took about 55% more diagonal steel in the same beam size, and all 700 beams pass.

§9.3.1.1, printed p. 45, also asks for pinching. The coupling beam hinge now has the [pinching of a tested short beam](../../../docs/source/components/sections/coupling_beam_hinge.py.md#pinching) (Koh et al. 2017, Table 2, p. 308, specimen P07). Sizes, bars and strength did not change. All trials run again with the new bars and the pinching.

## Same bars in all layouts and the elastic check of every member

M0 to M6 share one bar design since 25 December 2026, so the layouts differ only by their outriggers. The [review note](../../../docs/validation/20261225_COMMON_BARS/README.md) holds the results of gravity, ESM, MRSM and the elastic time histories of every member (NBC 105:2025 §§8.1.1–8.1.3, printed pp. 42–43). All members pass. The nonlinear trials run again with these bars.

New recorders in the nonlinear runs: support moments, energy of each member, brace force at midspan, and stress and strain of the tube and the ribs ([guide](../../../docs/source/components/nonlinear_time_history/full_recorders.py.md)).
