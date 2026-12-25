# 05 — Gravity-to-time-history OpenSees transition

**Q. What is the recommended sequence?** In each fresh analysis domain: validated geometric transformations and 3D materials, incremental NBC §5.2 gravity and convergence, check for unintended static EL patterns, `ops.loadConst('-time',0.0)`, `ops.wipeAnalysis()`, new damping/integrator/recorders and new Path/UniformExcitation pairs, then bounded diagnostics and complete XY/YX histories.

**Q. What must not happen?** Do not freeze gravity before convergence; do not invoke `ops.wipe()` when preserving state; do not freeze an unreviewed signed lateral static pattern and additionally drive full ground acceleration; do not call a diagnostic short run a complete code-accepted time history.

**When/where:** Before each LTH/NLTHA case at case boundary; preserve source hash, end of gravity, time-zero active patterns and initial support reactions in the isolated case manifest.

[Adopted review](../../07_TIME_HISTORY/20261113_NBC_GRAVITY_PRELOAD_TO_EQ_TRANSIENT_DECISION.md) · [Detailed signed EL Q&A](../02_PDELTA_INITIAL_STATES/01_SIGNED_EL_VS_GRAVITY_START.md) · [Q&A home](../README.md)

**Status:** existing runner already uses loadConst; native complete-history acceptance still open.

## Wall shear

NBC 105:2025 §9.3.3, printed p. 48, judges the nonlinear time history by storey drift and inelastic deformation. The 0.62√fck limit of Annex A §5.2, printed p. 77, is a rule for the factored design shear and is shown as an extra screen. Sources, results and options are in the [note on wall shear](../../../docs/validation/20261225_WALL_SHEAR_NLTHA/README.md).

## Coupling beams and the clauses of §9.3

The [clause check of 25 December 2026](../../../docs/validation/20261225_COUPLING_BEAM_AND_NLTHA_CLAUSES/README.md) compares the trials with NBC 105:2025 §9.3, printed pp. 45–48, and the coupling beams with Annex A §5.5, printed pp. 78–79. The diagonal bars now carry the axial force too. This took about 55% more diagonal steel in the same beam size, and all 700 beams pass.

§9.3.1.1, printed p. 45, also asks for pinching. The coupling beam hinge now has the [pinching of a tested short beam](../../../docs/source/components/sections/coupling_beam_hinge.py.md#pinching) (Koh et al. 2017, Table 2, p. 308, specimen P07). Sizes, bars and strength did not change. All trials run again with the new bars and the pinching.
