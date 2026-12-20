# Shared-node opening force checks

The [scanner](coupling_scan.py) checks the current three-station X lintels. The [builder](../../components/model/lintel_beam_hinge.py) supplies two linear elastic Timoshenko halves, a coincident pair of shear spring nodes and six vertically oriented elastic offsets for each opening. The scanner validates the element classes, directions, distinct node counts and connections at both jambs and both sides of the spring before reading forces. It rejects other geometries.

## Calling from a committed-state check

Use the verified native object-to-element mapping and opening IDs for the exact assembly. Supply all 100 openings or both openings of the [storey 13 cut](m6_joint_inertia.py.md). For the cut, construct the dictionary with `dict(zip(joint.OPENINGS, args[3], strict=True))`. Omitting it requires the 100-spring tag sequence and labels each group by its solver spring tag.

```python
from tools.kobe_recovery import coupling_scan as cs

groups = cs.inventory(op, spring_by_opening)
node_to_openings = cs.membership(groups)
before = cs.capture(op, groups)
op.reactions("-dynamic")
result = cs.compare(before, cs.capture(op, groups))
```

Initialize groups once, then sample before and after the existing assembly without advancing the clock. Take cached wall layer snapshots before calling any force query, including this scanner. It requests forces only for the coupling components. A displacement change makes the comparison inconclusive. A different clock raises an exception. Keep the signed events and check `balanced` even when `changed` is zero.

## Quantities and limits

- The [element resisting vector](https://openseespydoc.readthedocs.io/en/latest/src/eleForce.html) gives six global end actions at each node. The halves carry axial load along X. The vertical arms carry axial load along Z. With no distributed beam load and linear geometry, static actions must sum to zero including the undeformed span vector crossed with the J-end force in the moment check.
- Only the zero-length elements here expose material pairs. The [zero-length response](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/zeroLength.html) selects materials by position. Positions 1 through 6 map to UZ, UX, UY, RX, RY and RZ. Compare each signed action to the J-end component and deformation to J minus I. These are generalized forces (kN or kN·m) and deformations (m or rad). The elastic elements have no concrete material integration points. Inferring concrete stress in MPa from these checks would require an additional section model.
- Repeated-query changes are recorded exactly, including roundoff. The independent end consistency checks use the [existing spring recorder](layout_native_record.py) relative tolerance 1e−10, absolute force or moment tolerance 1e−8 and absolute translation or rotation tolerance 1e−12 in the respective model units. These are numerical checks. They cannot establish joint equilibrium with other elements, mass, applied loads and constraints. Retain the [free-node and cut checks](m6_joint_equilibrium.py.md) separately.

## Verification

An offline reconstruction of the two archived direct M6 mappings found 100 matching openings, 900 elements and 1,000 endpoint nodes for each orientation. A native 186-element cut check on the original runtime examined openings 462 and 710 (18 elements and 20 nodes) after gravity and at 0.0025 and 0.005 s. No action or deformation changes occurred on those three probes. This limited test verifies the recorder commands. Higher drift and whole-building performance require their own measurements.

Run `python -B -m pytest -q -p no:cacheprovider tests/test_coupling_scan.py`. Set `CS_DIRECT` to the private Direct directory and use the existing pinned `KOBE_WORKER_REPO` and `KOBE_REVIEW_WORKER` environment for the optional native check. The subprocess builds only the local cut.
