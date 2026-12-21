# NBC 105:2025 clause check of the OpenSees ESM and MRSM chain (V156)

Date: 2026-12-21. Model label: UNKNOWN (not observed).
Scope: the OpenSeesPy equivalent-static (ESM) and modal response spectrum (MRSM) runs of
`Saved_Project_V156` (copy), launcher 44 inputs: ULS, X, no eccentricity, soil C, Z 0.35, I 1.0,
Rμ 3.5, Ωu 1.4, Ωs 1.2, PHYSICAL_32 supports, SOURCE_DISTRIBUTED seismic mass.
IS 16700:2023 is checked only for the two project-adopted items (§7.2(d) and Table 5 slab Ig).

Source: NBC 105:2025 PDF. The equations whose text extraction was garbled were read from the
page images: §3.6.1–3.6.2 (printed pp. 19–20), Eq. 4.1(2) (printed p. 23), Eq. 5.1(1)–5.1(2)
(printed pp. 28–29). Clause text is cited, not copied.

This is a check of the analysis chain against the code. It is not engineering acceptance.

**Update (same day):** the open items below are resolved in
[the wall stiffness, mesh and torsion report](20261221_WALL_STIFFNESS_MESH_TORSION_SENSITIVITY.md):
walls now use Table 3-1 cracked stiffness (0.50 ULS / 0.70 SLS, default for new exports); the
periods are X 2.0386 s (with cracked walls Rayleigh X ≈ 2.04 s, so the §5.1 lesser value is
2.0386 s) and Y 1.922 s (replaces 1.702 s); the 10% beam torsional stiffness is not applied
because no beam reaches cracking torque. The tables below record the state before that update.

## Result in short

| Item | Status |
|---|---|
| Spectrum, Cd, V, k, kd, CQC, §7.5 scale, drift ×Rμ | Match the code (recomputed independently) |
| §3.6 combinations, λ, Table 5-1 seismic weight | Match the code |
| §5.1 period, X | **Does not follow §5.1.** 2.0386 s used; Rayleigh from the OpenSees ESM case is 1.705 s; §5.1 adopts the lesser |
| §5.1 period, Y | **Origin unknown.** 1.702 s used; 1.25×empirical is 1.922 s. 1.702 s is close to the model's X period (1.707 s): a likely X/Y swap |
| §3.4 Table 3-1, walls | **Not applied.** Walls are gross shells (1.0); Table 3-1 gives 0.50 cracked / 0.80 uncracked (ULS) |
| §3.4 beam torsion 10% | Not applied (gross J). The code says "recommended", for compatibility torsion |
| §3.2.1 ESM eligibility | ULS ESM not permitted (H 95 m, T > 0.5 s, irregular). ESM is a reference for §7.5 only. The run says so |
| §4.1.3 soil | Soil C from Annex C table; H > 40 m requires Vs30. The run reports "NOT VERIFIED" |

## Clause by clause

Independent values were recomputed by hand from the printed equations and compared with the
library (`components/nbc105`) and the saved run files.

| Clause | Code rule (printed page) | Run value | Independent value | Result |
|---|---|---|---|---|
| §3.2.1 | ESM ULS only if H ≤ 15 m, or T < 0.5 s, or regular and H < 40 m (p. 17) | not eligible, reference only | H 95 m, T > 0.5 s | OK |
| §3.4 Table 3-1 | beam 0.35/0.70, column 0.70/0.90, wall 0.50 or 0.80 / 0.70 or 0.90 (p. 19) | frames 0.35/0.70 ULS (`assembly.py` line 1917); walls 1.0 | — | Frames OK; **walls not applied** |
| §3.4 | RC beam torsion: 10% of uncracked, recommended for compatibility torsion | gross J | — | Not applied |
| §3.6.1 | 1.2DL+1.5LL; 1.2DL+0.5LL+S; DL+λLL±E; 0.9DL±E; λ 0.6 storage / 0.3 other (pp. 19–20) | `NBC105_2025_Linear_Load_Combinations.csv` | same | OK |
| §3.6.2 | non-parallel: E1 ± 0.3 E2 (p. 20) | library rows | same | OK (library) |
| §4.1.2 Eq. 4.1(2) | Ch = 1+(α−1)T/Ta; α; αTc/T; αTcTd/T² (p. 23); Ta = 0 for ESM | Ch 1.22635 at T 2.0386 | 2.5×1.0/2.0386 = 1.22635 | OK |
| §4.1.1 | C = Ch·Z·I | 0.42922 | 1.22635×0.35×1.0 | OK |
| §5.1 | adopt the lesser of 1.25×empirical and Rayleigh (p. 28) | X 2.0386 s | 1.25×1.6309 = 2.0386; Rayleigh 1.705 → **1.705 s** | **Not followed** |
| §5.1.2 Eq. 5.1(2) | T = kt H^¾, kt = 0.075/√Aw (p. 29) | Aw X 1.958, Y 2.203 m² | X 1.6309 s, Y 1.5376 s | OK |
| §5.2 Table 5-1 | DL + 0.3 other live, roof live nil | W 284,719.6 kN; gravity profile Live 0.3, Roof Live 0 | same factors | OK |
| Table 5-2 | RC dual system with shear wall: Rμ 3.5, Ωu 1.4, Ωs 1.2 | same | — | OK |
| §5.5.1 | ULS deflection × Rμ | MRSM ×3.5; ESM ×3.5×kd | — | OK |
| §5.5.3 | drift ≤ 0.025 ULS, Table 3-1 stiffness | max 0.0051 (MRSM), 0.0054 (ESM), storey 13 | — | Passes, but on gross walls (see §3.4) |
| §6.1 | Cd = C/(Rμ·Ωu) | 0.087595 | 0.42922/4.9 | OK |
| §6.2 | V = Cd·W | 24,940.05 kN | 0.087595×284,719.6 | OK |
| §6.3 | k = 1 to 2, linear between 0.5 and 2.5 s | 1.7693 | 1+(2.0386−0.5)/2 | OK |
| §6.5 Table 6-1 | kd 0.85 for 6+ storeys | 0.85 (25 storeys) | — | OK |
| §7.3 | ≥ 90% mass; modes ≥ 33 Hz need missing mass | UX 92.56%, no mode ≥ 33 Hz | — | OK |
| §7.4 | CQC | CQC, 5% damping | — | OK |
| §7.5 | S = V/VR when VR < V; forces, storey shears, reactions; not drift | S 1.0953; displacement scale 1.0 | 24,940.05/22,770.71 | OK |
| ESM equilibrium | — | base reaction = applied shear, error 3e-12% | — | OK |
| Member actions | — | 3,862 frames, end residual 6e-13 (ESM), 3e-13 (MRSM) | — | OK |

## §5.1 period: what changes

The ESM runner now writes `NBC105_ESM_Rayleigh_Period_<case>.json`. It computes Eq. 5.1(1) from
the case's own floor forces, Table 5-1 storey weights and diaphragm-master displacements, and
flags a design period above the Rayleigh period.

On V156, case ULS_X+_E0:

| Quantity | Value |
|---|---|
| 1.25 × empirical, X | 2.0386 s |
| Rayleigh, X (OpenSees ESM case) | 1.705 s (library `rayleigh_period_s` gives the same) |
| Adopted by §5.1 | 1.705 s |
| V at 2.0386 s (used) | 24,940 kN |
| V at 1.705 s | 29,819 kN (+19.6%) |
| MRSM §7.5 scale at 1.705 s | 29,819 / 22,771 = 1.3095 (used: 1.0953) |

So MRSM member forces, storey shears and reactions would rise by about 19.6%. Drift and
displacement do not change (§7.5 does not scale them).

Two cautions:

1. The Rayleigh period above uses gross walls. With Table 3-1 cracked walls the building is
   softer, the Rayleigh period longer, and 1.25×empirical (2.0386 s) may then govern again. The
   wall stiffness decision comes first.
2. The floor forces used k for 2.0386 s. A rerun at the adopted period changes k slightly; one
   rerun is enough to confirm.

Y: 1.25×empirical is 1.922 s; the model's Y period is 2.431 s, so §5.1 would adopt 1.922 s
(V 26,449 kN). The launcher used 1.702 s (V 29,872 kN), which is conservative but has no recorded
source. 1.702 s is close to the model's X period (1.707 s); the launcher may have swapped X and Y.

## IS 16700:2023 adopted items

| Item | IS 16700:2023 | Project | Result |
|---|---|---|---|
| §7.2(d) initial P-Delta | 1.2 DL + 0.5 IL ± 1.5 EL/WL, with cracked properties of §7.2 | `IS16700_INITIAL_PDELTA_FACTORS` 1.2/0.5/1.5; four signed cases (X±, Y±) converged before the ESM case | OK |
| Table 5 slab Ig | strength 0.25 Ig, serviceability 0.35 Ig, area 1.0 Ag | `slab_bending_factor` 0.25 / `_sls` 0.35 | OK |

IS 16700 Table 5 also lists walls at 0.70 Ig (strength). The project does not adopt that row;
NBC Table 3-1 governs walls, and it is not yet applied (above).

## Decisions for the user

1. Wall effective stiffness for ESM/MRSM: NBC Table 3-1 cracked (0.50 ULS / 0.70 SLS) or
   uncracked (0.80 / 0.90). This needs a cracking judgement per wall. The builder already has a
   wall-factor path (`research_elastic_walls`, 0.5/0.7) used by a research profile.
2. Design periods: adopt the §5.1 lesser value per direction (X 1.705 s on gross walls; Y
   1.922 s), recomputed after decision 1.
3. Beam torsional stiffness 10% (optional by the code wording).

Nothing in the saved project was changed. No design value was changed by this check.

## Files

- Runner change: `components/equivalent_static/calculation_and_gui.py` (Rayleigh record).
- Test: `tests/test_esm_rayleigh_period_record.py`.
- Member actions: `components/shared/member_actions.py`, `tests/test_member_actions.py`.
- Run scripts and logs: `engineering/agent_edits/2026-12-21/nbc105-esm-mrsm-clause-check.json`.
