# M6 Direct joint audit

Run from the checkout with a private Direct directory containing both XY and YX.

```powershell
python -B -m tools.kobe_recovery.m6_joint_audit "<Direct directory>"
```

The command reads static archive files only. It neither imports a live domain nor runs an analysis. It writes beneath `Window_245_345/JointAudit` and refuses to overwrite a different report. Identical files can be reused. Keep the archive, derived reports and model data private.

## Evidence

1. [The source audit](m6_connectivity.py) checks the XY source against the assembly data, including raw releases, offsets, slab mesh, edge intersections, support transfer, diaphragm membership and mapped solver tags. The companion YX files must match by SHA-256. The assembly receipts must agree on common scope, active element counts, damping, wall contact and five-step frozen gravity after removing orientation and timing fields. The checks cover shared-node Direct cases only.
2. The reconstructed graph discards superseded header cells and distinguishes link replacements by the [member inventory](m6_member_history.py). The retained wall panel tags must match the layered-core receipt. The [opening builder](../../components/model/lintel_beam_hinge.py) emits commands to a Python recorder. The audit checks tag order, actual end pairs, shared jamb and slab nodes, six stiff arms, two beam halves and the shear material in direction 3. The other five directions have finite stiff elastic materials. Spandrel display labels do not determine connectivity.
3. The graph uses only structural element incidence and shell boundaries. It omits diaphragm and base ties and omits both diagonal families from the reachability search. An independent [vertical path check](m6_diagonal_paths.py) follows downward wall edges and columns, with coordinates rounded to seven decimals in metres for collinearity. It keeps every original node tag. A separate distance search flags unexplained pairs within 1e−7 m even across rounding boundaries.
4. [Assembly constraints](../../components/model/assembly.py) retain UX, UY and RZ on each diaphragm master and fix UZ, RX and RY there. Physical slave nodes retain the latter three motions. At the base, [the transfer procedure](modal.py) constrains all six station DOFs to the first fixed anchor and distributes reactions to both fixed anchors for recovery. A station is an intermediate mesh point on a restrained wall line.

## Reading the files

- `Summary.json` records input digests, counts, the two critical levels, exceptional free leaves and force units in kN. `Report.md` summarizes conclusions and selected opening tags.
- `Joints.csv` lists all expected joint tags, coordinates in m, incident solver tags by family, near neighbours, retained constraint tags and the base node of each direct vertical path. `FREE` means outside the support and diaphragm sets. Element connections and finite spring stiffness still apply.
- `Openings.csv` lists all 100 opening objects with jamb nodes ordered bottom to top, slab seats from left to right, nearby retained panels and replacement element tags.
- `Transfer.csv` lists 148 column and diagonal members on storeys 13 and 25. Both endpoint paths run from the joint down to its fixed foot. List fields in the CSVs use spaces.

The captured commands come from the current builder and the archived model. They are checked against saved tags and counts. An independent live query of every element was unavailable. Reachability does not measure stiffness rank, member force, dynamic equilibrium, individual support reaction accuracy, construction details or seismic capacity. The archive has no applied RC joint offsets despite their presence in source metadata. The status is limited to topology.

Run the solver-free checks with `python -m pytest -q tests/test_m6_joint_audit.py tests/test_m6_connectivity.py`.
