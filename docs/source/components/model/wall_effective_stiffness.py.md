# wall_effective_stiffness.py — NBC 105:2025 Table 3-1 wall stiffness in the elastic model

**Python source:** [components/model/wall_effective_stiffness.py](../../../../components/model/wall_effective_stiffness.py)
**Caller:** `components/model/assembly.py` (`build_complete_model`, elastic mode; default set in `prepare_complete_export`);
`components/validation/stiffness_sensitivity.py` (`as_built_from_config`).

## What it does

NBC 105:2025 §3.4 Table 3-1 (printed p. 19) gives wall flexural stiffness as a fraction of gross: cracked 0.50 (ULS) /
0.70 (SLS), uncracked 0.80 / 0.90. Before this module the elastic model kept walls at gross stiffness.

The model config key `wall_flexural_stiffness_basis` selects:

| Basis | ULS | SLS |
|---|---|---|
| `GROSS` | 1.0 | 1.0 |
| `NBC_TABLE_3_1_CRACKED` (default for a new or rebuilt export; user decision 2026-12-21) | 0.50 | 0.70 |
| `NBC_TABLE_3_1_UNCRACKED` | 0.80 | 0.90 |

The builder multiplies the wall shell E by the factor, so membrane (in-plane) and plate stiffness both take it, as an
ETABS f11 = f22 = f12 = m11 = m22 = m12 modifier would. Thickness, mass and self-weight stay physical. Frame factors
(beam 0.35/0.70, column 0.70/0.90) and the IS 16700 slab factor are unchanged. Nonlinear wall models and the research
profile `LITERATURE_FRAME_NL_ELASTIC_WALL_V138` are not touched.

A saved export with no key stays `GROSS`. The config is hash-guarded: after changing the key, use Rebuild from saved
export (`prepare_complete_export`), which also adds the cracked default when the key is absent.

## Evidence

An explicit fixed-opening sensitivity uses the [NBC 105:2025 §3.4 Table 3-1 beam factors, printed p. 19](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=39) for 100 geometrically identified header objects only. The ULS shell E multiplier becomes 0.35 instead of 0.50. Both SLS factors are 0.70. The change affects axial and shear stiffness along with flexure. This scalar approximation needs independent physical calibration before design use. The code table gives flexural factors. No shear-capacity change follows from a stiffness assumption.

The solver validates the object set against both header and pier membership at build time. The original wall tags, mass, thickness, clear opening and wall-edge links remain. Reject combined shell overrides or competing hinge models. See [matched builds](core_trial.py.md).

V156 sensitivity and the direct-build check: `docs/validation/20261221_WALL_STIFFNESS_MESH_TORSION_SENSITIVITY.md`.

## Tests

`tests/test_wall_effective_stiffness.py`.
