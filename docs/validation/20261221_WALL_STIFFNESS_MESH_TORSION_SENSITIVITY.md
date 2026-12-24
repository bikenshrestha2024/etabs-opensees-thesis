# Wall stiffness, wall mesh and beam torsion: sensitivity checks (V156)

Date: 2026-12-21. Model label: UNKNOWN (not observed).
Model: copies of `Saved_Project_V156` (current wall mesh) and of the 1 m wall-mesh export.
Inputs: ULS, soil C, Z 0.35, I 1.0, Rμ 3.5, Ωu 1.4, Ωs 1.2, PHYSICAL_32 supports,
SOURCE_DISTRIBUTED seismic mass (NBC 105:2025 Table 5-1). Scripts:
`engineering/agent_edits/2026-12-21/wall_mesh_torsion_scripts/`.

These are solver results and code-clause checks. They are not engineering acceptance.

## Decisions

| Question | Decision | Basis |
|---|---|---|
| NBC Table 3-1 wall stiffness | **Cracked: 0.50 (ULS), 0.70 (SLS).** New exports default to `NBC_TABLE_3_1_CRACKED` | Sensitivity below; cracked is the lower stiffness and gives the larger drift |
| Beam torsional stiffness 10% (§3.4 note) | **Not applied.** No beam reaches cracking torque | Torsion check below: max 71 kN·m vs Tcr 164 kN·m |
| Switch `Saved_Project_V156` to the 1 m wall mesh | **Done on 2026-12-22 as a separate project** made by one command (section 7). `Saved_Project_V156` itself stays unchanged because it is hash-pinned evidence | 1 m mesh is 3–5% softer in period and about 7% higher in drift; design V unchanged with cracked walls |

## 1. Wall stiffness (NBC 105:2025 §3.4, Table 3-1)

Implementation: `components/model/wall_effective_stiffness.py`, config key
`wall_flexural_stiffness_basis` (`GROSS`, `NBC_TABLE_3_1_CRACKED`, `NBC_TABLE_3_1_UNCRACKED`).
The builder scales the elastic modulus of every `SHEAR WALL` shell (`ElasticMembranePlateSection`)
by the Table 3-1 factor for the limit state. Existing exports without the key stay `GROSS`;
`prepare_complete_export` writes the cracked default into new exports. Changing the key needs
"Rebuild from saved export" because the config is hash-guarded. The build prints
`[WALL FLEXURAL STIFFNESS BASIS]`.

Note on the scope of the factor: Table 3-1 gives a flexural factor. Scaling E scales membrane
and plate stiffness together, which also reduces in-plane shear stiffness. For a wall system this
is the usual practice for elastic shells and is on the soft side.

Periods (1.25 × empirical, §5.1): X 2.0386 s (Aw 1.958 m²), Y 1.922 s (Aw 2.203 m²).
The Y value of 1.702 s used in earlier runs had no source and is replaced by 1.922 s.

### Current wall mesh

| Walls | T1 / T2 / T3 (s) | Rayleigh X (s) | Adopted X (s) | V_X (kN) | Rayleigh Y (s) | Design drift X / Y |
|---|---|---|---|---|---|---|
| Gross 1.0 | 2.415 / 1.702 / 1.225 | 1.700 | 1.700 | 29,915 | 2.414 | 0.0064 / 0.0119 |
| **Cracked 0.50** | 2.780 / 2.042 / 1.595 | 2.040 | 2.0386 | 24,940 | 2.778 | 0.0077 / 0.0155 |
| Uncracked 0.80 | 2.536 / 1.810 / 1.339 | 1.808 | 1.808 | 28,125 | — | 0.0068 / 0.0130 |

Y adopts 1.922 s (1.25 × empirical) in every case; V_Y 26,453 kN.
Drift here is the unloaded ESM design drift (×Rμ, no P-Delta), used only to compare cases.

The direct cracked build (builder path, fresh export) gives 2.790 / 2.050 / 1.615 s,
Rayleigh X 2.048 s and drift X 0.00775, within about 1% of the parameter variant. It is slightly
softer because the fresh build also scales the shell drilling stiffness.

Reading: with cracked walls the Rayleigh X period (2.04 s) is about equal to 1.25 × empirical, so
§5.1 adopts 2.0386 s and the design base shear drops 17% from the gross case. Drift rises about
20–30%. Uncracked (0.80) lies between. Because cracked gives the larger drift and the code period
cap still governs V, cracked is the governing and adopted basis.

## 2. Wall mesh (current vs 1 m)

1 m mesh: 19,703 nodes, 23,012 elements.

| Walls | T1 / T2 / T3 (s) | Rayleigh X (s) | Adopted X (s) | V_X (kN) | Design drift X / Y |
|---|---|---|---|---|---|
| Gross | 2.497 / 1.785 / 1.290 | 1.782 | 1.781 | 28,589 | 0.0065 / 0.0126 |
| **Cracked** | 2.887 / 2.148 / 1.680 | 2.144 | 2.0386 | 24,981 | 0.0083 / 0.0166 |
| Uncracked | 2.626 / 1.900 / 1.410 | 1.896 | 1.896 | 26,858 | 0.0070 / 0.0138 |

The 1 m mesh is 3–5% longer in period and about 7% higher in drift than the current mesh for each
wall basis. That is the expected direction: the coarser mesh is stiffer (ShellMITC4 converges from
above in stiffness). With cracked walls both meshes adopt 2.0386 s, so the design V is the same.
Recommendation: use the 1 m mesh for drift and member actions.

*Correction, 2026-12-22:* wall bending is only part of the difference. The 32 supports hold the wall base at
separate points, and a finer mesh lets the base move more between them. With 32 supports the roof moves 10.5%
more on the 1 m mesh; with the whole wall base line held it moves 6% more. The first-storey wall share depends on
this assumption (71%, 59% and 55% on the source, 1 m and 0.5 m meshes, against a steady 75% with the base line
held). See [section 4 of the component report](20261222_COMPONENT_LOAD_TRANSFER_V156.md).

*Repeated on 24 December 2026* for the 12 m X walls and common sizes, straight in OpenSeesPy, with the same trend. See
[the direct check](../../REVIEW_MAIN/02_ESM/20261224_RAYLEIGH_LUMPED_MASS_AND_MESH_DIRECT_CHECK.md).

## 3. Gravity analysis without earthquake (1.0D + 1.0L)

Cracked-wall copy of V156, PHYSICAL_32, direct OpenSees gravity, no seismic load:

| Item | Value |
|---|---|
| Vertical reaction | 320,047.8 kN; residual −5.8e-11 kN |
| Frames | 3,862, end-equilibrium residual 8.5e-14, none missing |
| Shells | 10,400, none missing |
| Peaks | column N 13,747 kN; beam T 34.8 kN·m; wall Nyy 5,046 kN/m; wall Nxy 1,756 kN/m |
| Run time | 102 s |

Full gravity (100% DL + 100% LL) is not the seismic weight; the seismic weight (Table 5-1) is
286,448 kN. Total reaction balance does not show native ETABS equivalence.

Outputs now written by the gravity runner: `Gravity_<profile>_Member_Actions.csv` (N, Vy, Vz, T,
My, Mz at stations of every frame) and `Gravity_<profile>_Shell_Actions.csv` (Nxx, Nyy, Nxy, Mxx,
Myy, Mxy, Vxz, Vyz per wall and slab shell), each with an index JSON.

## 4. MRSM with cracked walls

X and Y, accidental eccentricity E0 and ±5%, T1_X 2.0386 s, T1_Y 1.922 s, 30 modes, 662 s.
Modal periods with seismic preload: 2.821 / 2.062 / 1.625 s. Mass participation X 94.99%,
Y 94.51%.

| Direction | V_raw (kN) | V_ESM (kN) | §7.5 scale | Max design drift | Base force equilibrium |
|---|---|---|---|---|---|
| X | 19,639 | 24,940 | 1.270 | 0.0062 | 0.48% |
| Y | 15,116 | 26,453 | 1.750 | 0.0088 | 0.62% |

Drift limit 0.025 (§5.5.3): passes. Member actions: residual 3.4e-13, none missing.
Shell actions: 10,400 shells, none missing; X_E0 wall peaks Nyy 9,511 kN/m, Nxy 3,286 kN/m.
MRSM shell actions are CQC envelopes of absolute values, scaled by §7.5; signs are lost.

## 4a. ESM with cracked walls (ULS X+, E0)

Generated ESM runner on the cracked-wall copy, T 2.0386 s, with the four signed initial
P-Delta reference cases (34 min in all):

| Item | Value |
|---|---|
| Design V | 24,940 kN; base reaction −24,940 kN; equilibrium error 3e-12% |
| Rayleigh T1 from this case (§5.1.1) | 2.059 s ≥ 2.0386 s used: `DESIGN_PERIOD_NOT_ABOVE_RAYLEIGH` |
| Member actions | 3,862 frames, end-equilibrium residual 5.7e-13 |
| Shell actions | 10,400 shells, none missing; wall peaks Nyy 10,558, Nxy 3,593 kN/m, Vyz 316 kN/m |

Slab in-plane resultants read about zero (1e-10 kN/m) because the rigid diaphragm constraint
carries the in-plane floor forces; slab bending and transverse shear are reported. Since 2026-12-22
`..._Diaphragm_Transfer.csv` gives the force each floor passes to walls, columns and braces. The in-plane
stress inside the slab still needs a semi-rigid floor model.

## 5. Beam torsion and the 10% torsional stiffness note (§3.4)

Table 3-1's note recommends 10% of the uncracked torsional stiffness for RC beams, for
compatibility torsion. The user's rule: apply it to the whole model only if beams fail in torsion.

Criterion (ACI 318-19 §22.7, used because NBC 105 gives none): threshold
Tth = 0.083 λ √fc′ Acp²/pcp and cracking Tcr ≈ 4 Tth. All beams are 600×800 M45
(fc′ ≈ 36 MPa): Tth 41.0 kN·m, Tcr 163.9 kN·m.

Demand per beam = |T| from gravity 1.0D+1.0L (bounds D+0.3L) + MRSM envelope |T| over the six
cases (the larger of X and Y, cracked walls):

| Demand | Max (kN·m) | p95 | Beams > Tth | Beams > Tcr |
|---|---|---|---|---|
| Gravity + seismic envelope | 71.1 | 59.7 | 920 of 3,300 | 0 |
| 1.5 × gravity | 52.2 | — | 1,000 | 0 |

Max / Tcr = 0.43. No beam cracks in torsion, so the 10% reduction is not applied. Torsion
exceeds the ACI threshold in about 30% of beams, so torsion reinforcement must still be designed
(this is a design check, not a stiffness change). If later design shows torsional cracking, the
reduction would be a config change applied to all beams, as instructed.

## 6. Recorders for ESM and MRSM

Both methods now write the same response families:

| Output | ESM | MRSM | Gravity |
|---|---|---|---|
| Storey forces, drift, displacement | yes | yes | displacement |
| Base reactions and equilibrium | yes | yes | yes |
| Frame actions N, Vy, Vz, T, My, Mz (SFD, BMD, axial, torsion) | `NBC105_ESM_<case>_Member_Actions.csv` | `<case>_Member_Actions.csv` | `Gravity_<profile>_Member_Actions.csv` |
| Wall and slab shell resultants | `NBC105_ESM_<case>_Shell_Actions.csv` | `<case>_Shell_Actions.csv` | `Gravity_<profile>_Shell_Actions.csv` |
| Rayleigh period record (§5.1) | `NBC105_ESM_Rayleigh_Period_*` | — (modal periods in result) | — |

ESM member and shell actions are seismic increments over the gravity preload (signed); MRSM
values are CQC envelopes (absolute). Combine with gravity per §3.6.

## 7. The 1 m cracked-wall project (2026-12-22)

`Saved_Project_V156` is documented evidence with a pinned data hash, so it is not overwritten. One command makes the
new project beside it (17 s):

```sh
python tools/rebuild_saved_project.py Saved_Project_V156 ../Saved_Project_V156_1M_CRACKED
```

| Item | Source mesh | 1 m project |
|---|---|---|
| Nodes / elements | 11,072 / 14,262 | 19,703 / 23,012 |
| Wall basis | `GROSS` | `NBC_TABLE_3_1_CRACKED` |
| Model data SHA-256 | `e2afded8…08aebb` | `3642ebe6…a7d745b7` |
| Gravity 1.0D+1.0L, vertical reaction | 320,047.8 kN | 320,047.8 kN |
| Gravity, largest downward displacement (cracked walls) | 26.1 mm | 27.4 mm |
| ESM X+ base shear (cracked walls) | 24,940 kN | 24,981 kN |
| MRSM §7.5 scale X / Y (cracked walls) | 1.270 / 1.750 | 1.320 / 1.798 |

Single support reactions differ by up to 1,144 kN between the meshes; compare pier forces, not single supports.
Component results of both meshes: [report of 2026-12-22](20261222_COMPONENT_LOAD_TRANSFER_V156.md).

The rebuilt project (66 MB) is not stored in the repository. The command gives the same data hash each time.
