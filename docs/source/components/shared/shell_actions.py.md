# shell_actions.py — wall and slab shell resultants for gravity, ESM and MRSM

The recorder refreshes reactions before each capture. It averages four-point responses in blocks of up to 512 shells using float64. Each shell keeps its original point order and eight local components. Other valid point counts use individual means. Missing or malformed results remain unavailable. The block size only limits temporary storage.

**Python source:** [components/shared/shell_actions.py](../../../../components/shared/shell_actions.py)
**Callers:** the generated gravity runner (`components/gravity/runner_source.py`), the generated ESM case runner
(`components/equivalent_static/calculation_and_gui.py`) and `components/response_spectrum/model_analysis.py`.
**Status:** solver output for wall and slab force maps; not design, not ETABS equivalence, not code acceptance.

## What it adds

Frame members have axial, shear, torsion and moment from [member_actions.py](member_actions.py.md). Walls and slabs are
ShellMITC4 elements, and until now no run wrote their internal forces. This module writes, per shell element, the
eight section resultants of `ElasticMembranePlateSection`:

| Resultant | Meaning (element local axes) | Unit |
|---|---|---|
| Nxx, Nyy, Nxy | membrane forces (in a wall: horizontal, vertical, in-plane shear flow) | kN/m |
| Mxx, Myy, Mxy | plate bending and twisting moments | kN m/m |
| Vxz, Vyz | transverse (out-of-plane) shear | kN/m |

Files per case: `<prefix>_Shell_Actions.csv` (one row per shell: tag, category WALL/SLAB/INCLINED, nodes, centroid,
area, local axes e1 and e3, eight resultants) and `<prefix>_Shell_Actions_Index.json` (schema `shell-actions-v1`,
peaks by category, missing elements).

Prefixes: gravity `Gravity_<profile>`; ESM `NBC105_ESM_<case>` (signed increment over the gravity state);
MRSM `<state>_<axis>_<E0|Eplus|Eminus>` (CQC envelope of each resultant, NBC 105:2025 §7.5 scale applied).

## Method

`eleResponse(tag, 'stresses')` returns the eight resultants at each of the four Gauss points; the value written is
their mean (element centre). `capture_resultants` first calls `ops.reactions()`: after a Linear-algorithm solve the
element's stored section state is not refreshed, and the response reads zero (found while testing).
Local axes follow `ShellMITC4::computeBasis` in the OpenSees source; for a wall panel numbered counter-clockwise from
the bottom left, e1 runs along the wall and e2 up it.

## Limits

- One bilinear element carries shear exactly only in the weak (nodal) sense. The centre shear flow of a single coarse
  element can differ from statics (test: 17.4 against 20 kN). Use pier cuts (launcher 44) for wall shear totals.
- MRSM envelopes are per resultant and not simultaneous.
- Element-centre values; peaks at wall ends and openings are under-read on a coarse mesh.

## Tests

`tests/test_shell_actions.py`: a vertical panel whose mean vertical flow carries the applied 100 kN exactly, and whose
shear flow is within 15 % of statics; slab category and file output.
