# damping_regions.py — implementation guide

**Source:** [components/nonlinear_time_history/damping_regions.py](../../../../components/nonlinear_time_history/damping_regions.py)
**Workstream:** 05 Damping. Added on branch `improve/damping-energy-viz` (2026-11-07).

## What it does

The [lintel model](../model/lintel_beam_hinge.py.md) defines the rigid-link tag interval. Elastic beams and embedded connectors in that interval are excluded from stiffness-proportional damping. Structural shells retain their damping assignment when a remesh places their tags inside that interval. [OpenSeesPy region command](https://openseespydoc.readthedocs.io/en/latest/src/region.html)

Assigns Rayleigh damping with two OpenSees `region` commands: structural elements (frame, core wall, slab) get `-rayleigh aM 0 0 bK`; lumped-mass nodes that belong to no structural element (diaphragm masters) get `aM` only. Elements whose `ops.eleType` is a link, truss or zero-length class (FVD `TwoNodeLink`, BRB/brace `CorotTruss`) are excluded, plus any tag in `rayleigh_excluded_element_tags`.

Inherent ratio: `inherent_damping_ratio` (fraction) defaults to **0.025**. Ratios above 0.025, up to the 0.05 cap, need `inherent_damping_five_percent: true`. Set that flag to reproduce runs made before 2026-11-07, which used a fixed 0.05.

Native facts this design relies on (OpenSeesPy 3.8.0, see the test):
* `Truss`, `CorotTruss` and `TwoNodeLink` ignore bK unless created with `-doRayleigh 1`. The former global `ops.rayleigh` therefore did **not** double-count on the current braces and FVD links; the region form is result-identical for them and stays correct if a device opts in.
* `region -node` also captures every element whose nodes all lie in the node set and resets its factors. A node region covering slab/beam nodes would erase their bK. Only orphan mass nodes go in the node region.

## The same damping forces in less time

With `elastic_shells`, the module stores the damping in a form that OpenSees evaluates faster. The damping matrix `C = alphaM·M + betaK·K` stays the same:

| Part | Usual form | Form used now | Why it is the same |
|---|---|---|---|
| Elastic slab shells (`ShellDKGQ`) | `betaKc`, the committed stiffness | `betaK0`, the initial stiffness | The stiffness of an elastic shell never changes. OpenSees stores the initial matrix once, but it forms and copies the committed one after every step |
| Mass part of all structural elements | `alphaM` on the elements and on the nodes | `alphaM` on the nodes only | The building has its mass on the nodes. The element mass is zero, but OpenSees still multiplies a 24 × 24 matrix of zeros for every wall element and iteration |
| Beams, columns, walls and coupling beams | `betaKc` | `betaKc`, unchanged | Their stiffness changes, so the committed matrix is needed |

The module does not assume this. It sets one fixed random velocity at all nodes, reads the damping forces of both forms and compares them. If they differ by more than 1e-12 of the largest force, for example because an element has its own mass, the usual form stays. The velocities are put back. The result is saved as `storage` in `Rayleigh_Damping_Assignment.json`. Only an elastic `ShellMITC4` may be listed. Another element type is refused.

Code read for this: `Element::setRayleighDampingFactors`, `Element::commitState`, `Element::getRayleighDampingForces`, `ShellDKGQ::getInitialStiff`, `ShellMITC4::getInitialStiff`, `ShellMITC4::getTangentStiff` and `E_SFI_MVLEM_3D::getMass` in the [OpenSees source](https://github.com/OpenSees/OpenSees). Timing: [speed study](../../../validation/20261223_NLTHA_SPEED/README.md).

## References

Charney (2008) doi:10.1061/(ASCE)0733-9445(2008)134:4(581); Zareian & Medina (2010) Comput. Struct. 88(1-2):45-53; PEER TBI 2017; LATBSDC 2020; NBC 105:2025 §8.1.1 as cited in the repo (verify the clause text). Tag convention: [REF_TAG_CONVENTION.md](../../../../docs/REF_TAG_CONVENTION.md).

## Verification

Tests: `tests/verify_damping_regions.py` and [`tests/test_damping_same_forces.py`](../../tests/test_damping_same_forces.py.md). Passing tests establish solver behaviour on small test models or synthetic data. They do **not** establish convergence, calibration or NBC acceptance of the thesis building.

[Guide index](../../00_SOURCE_GUIDE_INDEX.md) · [Thesis gates](../../../../docs/00_THESIS_ACCEPTANCE_GATES.md)
