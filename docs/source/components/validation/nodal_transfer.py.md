# nodal_transfer.py — node-to-node and element-to-element transfer check

[`nodal_transfer.py`](../../../../components/validation/nodal_transfer.py) checks how force passes through an
assembled OpenSees domain at its current static state. The writer is
[`nodal_transfer_report.py`](../../../../components/validation/nodal_transfer_report.py), and
[`39_NODAL_TRANSFER.py`](../../../../39_NODAL_TRANSFER.py) is the numbered launcher
([guide](../../../programs/NODAL_TRANSFER.md)). **Diagnostic only, not engineering acceptance.**

It generalises the per-node end-action balance in `Cut.sample` of
[`tools/kobe_recovery/m6_joint_equilibrium.py`](../../../../tools/kobe_recovery/m6_joint_equilibrium.py) (storey 13
M6 cut, left unchanged) to any model, the main building included, and adds constraint transfer and element
families. The rigid-diaphragm virtual-work transfer follows
[`tools/kobe_recovery/nodal_sources.md`](../../../../tools/kobe_recovery/nodal_sources.md).

## Basis in the OpenSees source (commit 7c26b36, 2026-12-18, read 2026-12-21)

| Source line | What it establishes |
|---|---|
| [`Domain::calculateNodalReactions`](https://github.com/OpenSees/OpenSees/blob/7c26b36b711664930be16e585a7daa82d6a5a918/SRC/domain/domain/Domain.cpp#L3886-L3904) | `reactions()` re-applies the loads, resets every node, then adds each element's resisting force |
| [`Node::resetReactionForce`](https://github.com/OpenSees/OpenSees/blob/7c26b36b711664930be16e585a7daa82d6a5a918/SRC/domain/node/Node.cpp#L2177-L2207) | With the default flag the reaction starts as −(unbalanced load), with no inertia or damping |
| [`Node::getUnbalancedLoad`](https://github.com/OpenSees/OpenSees/blob/7c26b36b711664930be16e585a7daa82d6a5a918/SRC/domain/node/Node.cpp#L1044-L1059) and `OPS_nodeUnbalance` | `nodeUnbalance` returns that applied nodal load vector |
| [`OPS_eleForce`](https://github.com/OpenSees/OpenSees/blob/7c26b36b711664930be16e585a7daa82d6a5a918/SRC/interpreter/OpenSeesOutputCommands.cpp#L1128-L1200) | `eleForce` returns the element's `forces` response, which is not guaranteed to equal the resisting force for every element |
| `OPS_getConstrainedDOFs`, `OPS_getNDFF` (same file) | Constrained DOFs are returned 1-based; `getNDF(node)` returns a one-item list |

So, at every node and DOF:

    residual = Σ element end forces (eleForce, split per node) − applied nodal load (nodeUnbalance)
             = nodeReaction                                       (by construction in OpenSees)

## Checks, in order

| Check | Pass condition | Meaning when it fails |
|---|---|---|
| Nonfinite values | Every force, load and reaction is finite | A failed or diverged state (NaN). Status `NONFINITE_VALUES`. |
| Load state | Some load or element force is nonzero | An unloaded or reverted domain is not reported as balanced. Status `NO_LOAD_STATE`. |
| Element force split | Length of `eleForce` = sum of its nodes' DOF counts | That element cannot be split per node. Status `INCOMPLETE_ELEMENT_FORCES`. |
| Snapshot consistency | residual = `nodeReaction` | An element's `forces` response is not its global resisting force. Status `SNAPSHOT_INCONSISTENT`. |
| Free-DOF balance | Residual ≈ 0 on every DOF that is not fixed, constrained, or receiving constraint transfer | Out-of-balance force at a node (unconverged state or a broken connection). Status `FREE_DOF_IMBALANCE`. |
| Constraint transfer | At each retained node, its residual plus the transferred constraint actions ≈ 0 on its free DOFs | Constraint actions do not close at the master. Status `CONSTRAINT_TRANSFER_OPEN`. |

The first failing check sets the status. Otherwise it is `BALANCED_WITHIN_SCREENING_TOLERANCE`. A value is flagged
only when it exceeds both 1e-4 kN (forces) or 1e-3 kN m (moments), the numerical limits already used by
`m6_joint_equilibrium.balanced`, and 1e-6 × (Σ|end forces| + |applied|) at that node and DOF. These are screening
values, not code or literature limits.

### Constraint transfer

A constrained node's residual on its constrained DOFs is the action the constraint applies to it. With rigid
kinematics u_c = u_r + θ_r × d (d from the retained to the constrained node), virtual work gives, at the retained node,
F_r = F_c and M_r = M_c + d × F_c, using only the constrained DOFs. Constraint forces do no work on compatible
motion, so the retained node's residual plus all transferred actions must be zero on its free DOFs. The kind is inferred
from geometry and DOFs, because OpenSeesPy does not expose the constraint matrix:

| Kind | Rule | Transfer |
|---|---|---|
| `coincident` | Nodes at the same point | Direct |
| `translations_only` | Only DOFs 1–3 constrained (equalDOF, rigidLink bar) | Direct, no moment |
| `rigid_diaphragm` | DOFs (1, 2, 6), (1, 3, 5) or (2, 3, 4) with both nodes in that plane | Force plus d × F about the normal only |
| `rigid_link_beam_assumed` | All six DOFs, nodes apart | Force plus d × F (labelled as an assumption) |
| `unresolved` | Any other case (for example equalDOF with rotations on separated nodes) | Not transferred; counted per master |

The main model uses `rigidDiaphragm(3, master, *slaves)` with the master fixed in UZ, RX and RY
(`components/model/assembly.py`), so its slaves are the `rigid_diaphragm` kind.

### Element families

Each element is grouped by a user name (`families` in the snapshot or `--groups` in the launcher, for example
"coupling beam" or "FVD link") or else by its OpenSees type plus a geometric class: `vertical`, `horizontal`,
`inclined` or `zero_length` for two-node elements; `vertical_plate`, `horizontal_plate` or `inclined_plate` for
plates (from the normal through the diagonals). So a ShellMITC4 wall and a ShellMITC4 slab are separate families
without labels. At every node shared by two or more families the report lists the force each family delivers.
`support_share` gives each family's share of the reaction on fixed DOFs only (a diaphragm master is fixed in UZ, RX
and RY only). Σ support_share − applied_at_supports = support_reaction_total.

## Verified

* `tests/test_nodal_transfer.py`: hand-solved cantilever and two-column diaphragm (torsion 4 kN m closes), each
  failure status, transfer kinds, plate and bar classes, family shares, a JSON round trip and a fake domain.
* The same file has an OpenSeesPy test (skipped when openseespy is absent). It covers a rigid diaphragm, two ShellMITC4
  wall panels, an elasticBeamColumn, an ASDEmbeddedNodeElement and an inclined twoNodeLink with member and
  nodal loads. It was run with OpenSeesPy 3.8.0 installed outside the project environment and passed: balanced, with reactions
  UX −54, UY −20 and UZ 307 kN, as computed by hand. Separate checks also found forceBeamColumn, corotTruss and zeroLength
  consistent with `nodeReaction`. E_SFI_MVLEM_3D (nonlinear walls) was not checked. The snapshot consistency check
  will flag it if its `forces` response differs.
* Not yet run on the full building in this repository. Run launcher 39 on Windows/Spyder and review the outputs.

## Use on any domain (M6 cuts)

```python
from components.validation.nodal_transfer import analyse, snapshot_from_domain
from components.validation.nodal_transfer_report import publish, save_snapshot
snap = snapshot_from_domain(ops, label="M6 storey 13 cut", state="gravity", families={4101: "coupling beam"})
save_snapshot("snap_storey13.json", snap)            # later: launcher 39 --snapshot ... --out ...
publish(analyse(snap), dict(label="M6 storey 13", state="gravity"), "out_folder", snapshot=snap)
```

## Limits

* Static state only. Inertia (nodeMass × accel) and Rayleigh damping forces are not included, so a dynamic step will
  show them as free-DOF residuals. A per-step dynamic version is a later task.
* Viscous (Maxwell) FVD links carry no force in a static gravity state. Their transfer matters in time history.
* Element self-equilibrium is not checked, because member loads make end-force sums nonzero.
* Constraint kinds are inferred, not read from the constraint matrix.
* No NBC 105:2025 or IS 16700:2023 clause sets these tolerances. No literature value is used.
