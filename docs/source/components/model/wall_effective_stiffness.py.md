# wall_effective_stiffness.py — NBC 105:2025 Table 3-1 wall stiffness in the elastic model

The compatibility trial accepts a 600 × 1050 mm frame beam only with a matching section override, matching assembled name and unchanged eligible beam IDs. Fail closed if the section is missing or geometry changes the candidate set. NBC 105:2025 §3.4, p. 19 informs the 0.10J trial. Verify torsion classification and the Annex A §4.1.1 clear span limit separately.

**Python source:** [components/model/wall_effective_stiffness.py](../../../../components/model/wall_effective_stiffness.py)
**Caller:** `components/model/assembly.py` (`build_complete_model`, elastic mode; default set in `prepare_complete_export`);
`components/validation/stiffness_sensitivity.py` (`as_built_from_config`).

The torsion trial finds its beams by the section name of the trial, so any beam size of [core_trial](core_trial.py.md) works.

## Selective beam widths at 4 m storey height

`Selective650_4000` uses 650 × 1,050 mm as the ordinary beam. The integer `beam_widths_mm` map covers every beam object from 650 to 900 mm in 50 mm steps. Only widened objects receive `frame_property_overrides`. The torsion check compares each override and assembled segment with the schedule, including segments outside the candidate set. A missing or inconsistent assignment stops the check.

`Depth650_4000` also supplies a `beam_depths_mm` entry for each of the 750 beam objects. The original selective schedule alone may omit this map and use a fixed 1,050 mm depth. The torsion screen checks width ≤ depth, the exact assembled section name and both physical dimensions on each segment. A change of depth alone requires an assembly override. Storeys 12, 13, 24 and 25 remain excluded by diaphragm level even when the two truss storeys are shorter. This is a compatibility screen only. Adjacent longitudinal bar continuity, joint transfer and torsion classification require separate checks.

The same eligibility test then runs for every object using its assigned section. Slab continuity, end releases, column supports, exclusion of wall and brace nodes and protected storeys still govern. Widening an eligible beam keeps its classification. The shared elastic and designed nonlinear builders use the existing factor on each eligible beam's own torsion constant. The test in [test_wall_effective_stiffness.py](../../../../tests/test_wall_effective_stiffness.py) covers a widened two-segment member and a one-sided slab edge. This verifies the assignment logic only. Engineering confirmation of compatibility torsion remains open.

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

## Opening shells and explicit coupling beams

A size study reduces the stiffness of the 100 shells above the openings in the elastic model. The coupling beam analysis before a nonlinear run removes these shells and puts beam elements with their own effective stiffness in their place. The shell factor then has nothing to act on. `replaced_openings` checks that every shell with a factor is replaced and stops otherwise.

## Evidence

### Guided displacement test for one fixed opening mesh

The optional `--guided-header` comparison retains the same two 1.0 × 1.5 m ShellMITC4 panels per 2 m opening. It checks all 100 panel pairs, M45, 500 mm thickness, Poisson ratio 0.2 and unsplit topology. For this specific research trial the external reference is [PEER Tall Buildings Initiative, Guidelines for Performance-Based Seismic Design of Tall Buildings, v2.03 (2017), Table 4-3, PDF p. 73](https://peer.berkeley.edu/sites/default/files/publications/tbi-working-group-led-by-co-chairs-ron-hamburger-and-jack-moehle_10.9.2017.pdf#page=73). This is a supplementary sensitivity. Neither NBC nor IS specifies the resulting multiplier.

The [coupling-beam routine](../sections/coupling_beam_hinge.py.md) gives an effective flexural ratio of 0.093333 for L/h = 2/1.5 and shear rigidity 0.4 EA. Use the sum of flexure and shear compliance, L³/(12 EIeff) + L/(0.4 EA). At E = 33,541,020 kN/m² the reciprocal is 583,724.93 kN/m. The reference axial stiffness is EA. A scalar shell cannot independently reproduce all three.

The [regression test](../../../../tests/test_core_trial.py) fixes one end face and translates the opposite face vertically by 1 mm without rotation. The intermediate nodes are free. Divide the sum of the vertical reactions on the translated face by 0.001 m and check the opposite resultant. The gross 2 × 1 patch yields 3,934,842.16 kN/m or K/E = 0.1173143262987013 m. Dividing the target stiffness by the patch stiffness gives 0.1483477377930417. Use this one factor for both trial limit states. Repeat with reversed panel orientation. This factor cannot transfer to a refined mesh.

The same patch at the earlier 0.35 multiplier gives 1,377,194.76 kN/m. An 8 × 4 patch gives 1,032,040.03 kN/m. A 32 × 16 patch gives 976,126.39 kN/m. These patch results are mesh dependent. The tower includes slab and jamb restraint, so its end conditions differ. This trial changes axial, transverse and rotational behaviour. It does not establish physical calibration, strength or approval for nonlinear use. Preserve the earlier NBC factor run in the comparison.

An explicit fixed-opening sensitivity uses the [NBC 105:2025 §3.4 Table 3-1 beam factors, printed p. 19](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=39) for 100 geometrically identified header objects only. The ULS shell E multiplier becomes 0.35 instead of 0.50. Both SLS factors are 0.70. The change affects axial and shear stiffness along with flexure. This scalar approximation needs independent physical calibration before design use. The code table gives flexural factors. No shear-capacity change follows from a stiffness assumption.

The solver validates the object set against both header and pier membership at build time. The original wall tags, mass, thickness, clear opening and wall-edge links remain. Reject combined shell overrides or competing hinge models. See [matched builds](core_trial.py.md).

V156 sensitivity and the direct-build check: `docs/validation/20261221_WALL_STIFFNESS_MESH_TORSION_SENSITIVITY.md`.

## Tests

`tests/test_wall_effective_stiffness.py`.

## Recorder audit and stiffness review

NBC 105:2025 §3.4, Table 3-1 and the paragraph immediately below it, printed p. 19, recommend 10% torsional stiffness for cracked RC beams under compatibility torsion only. [Official text](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=39). The sensitivity includes continuous 600 × 800 RC beam objects between columns, with a slab on both sides of every segment. Wall, brace, transfer level and released members stay outside. The screen cannot establish that equilibrium torsion is absent. Confirm alternate load paths before adopting any reduction.

## Section sizing and source wall

The separate equal-area pilot uses a 480 × 1000 mm beam on the same objects. Recompute the screen with that section only where the sizing plan explicitly requests it. Neither choice changes the 42 eligible object IDs.

## Beam 800 × 1,050 mm with 4.00 m storeys

For 25 levels, exclude storeys 12, 13, 24 and 25 using diaphragm elevations. The comparison at 4.0 m retains the transfer-storey exclusions. See the [evidence and limitations](../../../validation/20261227_BEAM800X1050_STOREY4000/README.md).
