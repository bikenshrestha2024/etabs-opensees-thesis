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

## Which seconds does a quick check run?

Since 27 December 2026 every short nonlinear run of M0 to M6 uses one fixed set of intervals, for XY and for YX, by decision of the project owner. They come from the second at which each beam, column, wall with its steel plate, coupling beam, brace and damper is loaded most in the eight matched earthquakes. [Report with all times](../../../REPORTS/STUDIES/Peak_Times_8_Earthquakes/Peak_Times_and_Intervals.docx) · [Workbook](../../../REPORTS/STUDIES/Peak_Times_8_Earthquakes/Peak_Times_and_Intervals.xlsx) · [Settings](../../../REPORTS/STUDIES/Peak_Times_8_Earthquakes/Intervals.json)

**Why not the seconds around the ground peak?** The building needs about 2 s for one swing. Its largest forces come later than the ground peak, and at different times for different members.

**How were the times found?** Each pair acts on 48 modes of the assembled model with P-Delta and the damper law (Lin and Chopra 2002, [doi:10.1002/eqe.179](https://doi.org/10.1002/eqe.179)). The slow modes lose stiffness with drift. Modal responses stay a useful description after yielding (Chopra and Goel 2002, [doi:10.1002/eqe.144](https://doi.org/10.1002/eqe.144)). The loss of stiffness is fitted to nonlinear runs of this project and is no published value. [Method](../../../docs/source/components/nonlinear_time_history/member_windows.py.md) · [Choice of the intervals](../../../docs/source/components/nonlinear_time_history/member_windows_report.py.md)

**What does it not show?** NBC 105:2025 main code §9.3, printed pp. 45–48, asks for full records and, in §9.3.2.3(c), p. 47, for both orientations. A quick check starts from rest and ends early. It guides sizes, bars and dampers and accepts nothing.
