# 44 — Coupled wall check (shear walls with openings and coupling beams)

Shows, storey by storey, how the three wall piers (P1, P2, P3) and the four lintel stacks (S1–S4) carry the
earthquake load:

* pier axial force, shear and moment at every floor cut;
* coupling-beam shear and chord rotation, with the lintels as wall shells and as the TBI / Naish beam-plus-hinge
  candidate, compared;
* degree of coupling, and the walls' share of storey shear and overturning;
* the NBC Annex A §5.5.2(a) diagonal trigger and the Naish 2013 Table 5 rotation screen.

**Elastic screen, earthquake load only, not engineering acceptance.** Method, sources and limits:
[coupled_wall](../source/components/validation/coupled_wall.py.md).

## 1. Spectrum file

A JSON file with the NBC 105:2025 inputs of the case:

```json
{"limit_state": "ULS", "soil": "C", "Z": 0.35, "I": 1.0, "rmu": 3.5, "omegau": 1.4, "omegas": 1.2,
 "damping": 0.05, "T1_X": 2.04, "T1_Y": 1.70}
```

T1_X and T1_Y are the adopted periods for ESM (§5.1) and the §7.5 scale. Take them from your adopted ESM
calculation; the numbers above are an example only.

## 2. Run (main building and M6)

```powershell
python 44_COUPLED_WALL_CHECK.py --exports 'D:\Thesis\Main export' 'D:\Thesis\M6 export' `
  --spectrum 'D:\Thesis\spectrum_ULS.json' --out 'D:\Thesis\coupled_wall_check'
```

* `--lintel-models`: default `SHELL TBI`; add `NAISH` for the Naish stiffness.
* `--modes`: default 30. Check the modal mass in `Summary.csv`.
* `--fck`: default from the lintel material grade (M45 → 45 MPa). `--fy` (default 500, Fe500) and `--alpha`
  (default 33°, assumed).
* The export must be assembled (`prepare_complete_export`). Nothing in the export is changed.

Each run takes about five minutes on the main building (one eigen analysis, ESM and one solve per mode).

## Outputs

| File | Content |
|---|---|
| `Coupled_Wall_Check.docx` | Word report: read first, summary, figure, lintel model comparison |
| `Coupled_Wall_Check.xlsx` | Excel: inputs, all tables, read first |
| `Coupled_Wall_Check.png` | DC and the walls' overturning moment against height; design shear of S1 with the trigger |
| `Summary.csv` | per export, lintel model and direction |
| `Degree_Of_Coupling.csv` | per level (ESM) |
| `Pier_Forces.csv` | per pier and level: ESM axial force and beam transfer, RSA V, N, M |
| `Coupling_Beams.csv` | per lintel: design shear, τ, trigger, rotation and screen |
| `Lintel_Model_Comparison.csv` | each lintel model against `SHELL` |
| `Modes.csv`, `Coupled_Wall_Check.json` | periods; full result |

## How to read it

* DC near 1 means the walls resist overturning mostly by the axial couple of the piers (strong coupling).
* `WALL_OVERTURNING_REVERSED` rows near the outrigger and cap truss: the walls there are pushed back by the truss.
  `WALL_OVERTURNING_SMALL`: the walls carry under 5 % of the overturning there, so DC is not meaningful.
* `beam_transfer_ratio` ≠ 1: slabs and the outrigger also carry axial force into the piers.
* The rotation screen uses a demand-based Vn, so every beam shows the same θ_d/θ_y; compare plastic/a and
  plastic/b, and check the provided diagonals separately.

## Next step

NLTHA with recorders at the same wall cuts and lintel springs (separate task).
