# P28 moving levels · RC beams and CHS members

[Source](../../../../components/nbc105/p28_move_members.py) · [Tests](../../../../tests/test_p28_move_members.py) · [Movable plan tracks](../model/p28_transfer_beams.py.md) · [Brace assumptions and sources](p28_brace_path.py.md)

This reader checks completed direct OpenSeesPy trials. It leaves structural models, load vectors and solver files unchanged. The current 480 × 1200 mm trial follows five plan lines at each selected level. A change of outrigger position requires a new solution with the actual brace and device layout. Beam selection alone only changes which spans receive the deeper section.

## Reproduce in the project environment

```python
from pathlib import Path
from components.nbc105.p28_move_members import build, layout

root = Path("../outputs/Common480_SHS350x16_R90x14_P28")
run = Path("../outputs/P28_Move/Run")
out = run.parent / "Review/Members"
# For a single completed layout use layout(root, run, out, "M1").
summary = build(root, run, out)
```

Use a separate output directory for each level list. The per-layout tables are replaced on rerun. `Summary.csv` records the solver trial fingerprint, coverage, peak ratios, counts and open status. M0 and M2 have zero CHS members, with a header only in `CHS.csv`. The reader checks the source, configuration, load and design fingerprints, trial member sections, active tags and widths, workbook-based response spectrum scaling, force file hashes and static case coefficients. It rejects missing cases and mixed level lists. Physical beam segments keep their solver tags and orientation. The original reference has 750 beam objects split into 3,300 segments and 1,750 reinforcement zones per layout. Coupling beams and FVD links are separate families and excluded here.

## Reading the force screens

- `gravity` is the full 1.0D + 1.0L response. `ULS_gravity` is the 1.2D + 1.5L response. They use distinct recorder files.
- `ESM_ULS` retains all 16 signed combinations of the two gravity bases, axes, lateral signs and eccentricities. It is a comparison for this project. `ESM_SLS` contains eight signed cases. Service forces are screened against section strengths. Crack width and deflection require separate checks.
- `IS_INITIAL` is the separate eight-case IS 16700:2023 §7.2(d) P-delta sensitivity at 1.2D + 0.5L ± 1.5E. Its ratios are diagnostic. Use the drift and stability results for that stage. Do not combine its counts with NBC strength counts.
- Each `MRSM_*_bound` starts at the matching signed 1.0D + 0.3L preload and adds the six already-scaled global CQC magnitude arrays as independent component bounds, one direction and eccentricity at a time. The radius in local axes is |R| × CQC. This retains the adverse projection onto diagonal members. The axial capacity check considers both ends of the interval and every enclosed interaction-curve knot. Spectral component concurrence and modal signs cannot be recovered. A flagged box requires review. A box below unity does **not** certify the MRSM design, including its 0.9D stability case. No extra force scaling, drift factor or ESM superposition is applied.
- Static vectors use signed local transformations and reverse the I-end to the internal section convention in [linear foundation combinations](../../../../components/nbc105/linear_foundation_combinations.py). They are resolved from global element end forces. The native local-force response can differ, particularly under geometric transformations. No NLTHA data are transferred.

## RC trial

`Beams.csv` begins with the pinned reserve schedule. It applies the selected links without reducing existing diameter, leg count or link frequency. The projected ties follow the corresponding level-13 tracks, accounting for beam orientation. The project close-link option caps spacing at 100 mm. Longitudinal steel increases where the new depth requires more minimum area. A face entry lists count, diameter in mm and number of layers. Side entries give rows and diameter at each side. Existing zone extents are preserved for traceability. Check the extent of each new end zone before detailing.

`NMT` uses axial compression, strong-axis My and the equivalent torsional moment at the project's design face and segment stations. The local axial convention is positive tension. `VT` uses the resultant of Vy and Vz plus torsion at both ends of every segment, using the [saved hoop method](p28_window_check.py.md). The governing case belongs to the larger of these two use ratios. The [section engine](rc_section_design.py.md) supplies the interaction curve, minimum b·d ratio and equivalent torsion model. Project references include NBC 105:2025 Annex A §§4.1.2–4.1.3, pp. 60–64 and IS 456:2000 §§38, 40, 41. This screen excludes weak-axis flexure, full joint capacity, independent-frame actions and the separate Annex B and IS shear studies.

`Transfer.csv` rechecks a second symmetric proposal at the same calculated forces. In the level 13/25 comparison the nominal bars **per face** are as follows.

| Level | Column end | Middle | Wall end |
|---|---:|---:|---:|
| 13 | 8 Ø32 in two layers | 6 Ø25 | 10 Ø32 in two layers |
| 25 | 6 Ø25 | 4 Ø25 | 7 Ø25 |

Other selected levels use the non-roof template subject to the existing face area. This option uses six-legged Ø12 closed links at 75 mm or closer and three Ø12 side bars per side. `proposal_peak` and `proposal_flags` combine the revised transfer zones with all remaining beam zones. The schedule is common across layouts. No material or gross section stiffness was changed to obtain these alternative ratios.

`transfer_sway_proxy` is the maximum separate capacity-shear sensitivity over transfer zones, repeated for reference. It combines the overstrength end-moment sum over the assumed 5.075 m clear span with the largest simple-span gravity shear among the full, factored and modal preload captures, plus the largest recorded torsion outside IS_INITIAL. No concurrent 1.0D + 0.5L capture exists here for the project's dedicated capacity-shear check. The proxy cannot replace it.

`run_stub_mm` and `trial_stub_mm` compare the modelled extension with [source_hook](../../../../components/nbc105/size480_cages.py) for each exterior bar arrangement using the project's separated hooks, NBC 105:2025 Annex A §4.4.2 and Figs. 4-11 and 4-12, pp. 72–73. This geometry reserves the previous depth for the vertical tail. `stub_extra_kN` sums the unmodelled extensions at 25 kN/m³ on the 480 × 1200 mm section. These are outstanding geometry and loading differences. Recheck actual bends, anchorage, joint forces, stubs and updated gravity and seismic mass before adopting revised steel.

## Steel trial

`CHS.csv` reports actual leg tags, separate maximum tensile and compressive demands in kN, axial resistance and governing record. Full pin length with K = 1, the 0.93t resistance assumption and the separate IS 800 curve c and AISC comparisons come from the [brace study](p28_brace_path.py.md). The nominal 323.9 × 35 mm trial uses the existing steel axis. No enlarged end, rib, FVD or gusset stiffness is credited.

`CHS_options.csv` uses those same forces at 35, 38 and 40 mm. The thicker sections are unsolved alternatives. The added dead weight uses the actual number and length of active legs, their source unit weight and nominal area difference. `I_change_pct` compares nominal circular second moments. Changing tube thickness alters stiffness, inertia, modal properties and connection demands. Repeat the global analysis for any selected option. `plain_CJP_F2_use` is an expected-force transfer sensitivity under the existing AISC 341-22 assumptions. It does not establish a weld design. Product dimensions, grade, tolerances, supply, end restraint, cyclic capacity and detailing remain unverified.
