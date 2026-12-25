# Elastic wall-edge replay

## Derived outrigger layouts

The 25-storey parent and its M0–M4 layouts have different frame counts.
The original elastic replay failed its geometry check on M0. A shell's
element tag is 100000 plus the frame count plus its one-based position in
the ordered shell list. For brace changes only, `plan_for_model` and `rebind_plan` check
the parent data hash, recorded config hash and original plan when available, all nodes, supports,
diaphragms, ordered shells and non-brace frames. Each split must identify
the original wall and ordered nodes. A private copy shifts parent, child
and connector element tags by the frame count difference. Node tags,
interpolation nodes and penalties stay fixed. The original runtime checks
still verify element ownership, uniqueness and installed connectivity.
A moved or edited parent requires re-establishing the source evidence.
Never reuse elastic shells as calibrated nonlinear wall regions.

`apply_elastic_wall_edges` installs a reviewed connector and wall-return mesh inventory in a fresh elastic OpenSees domain. The config embeds the inventory, so changing it changes the assembled config and model fingerprints. `geometry_sha256` binds the plan to the same structural coordinates and connectivity. The assembly requires the 32 physical foundations when the plan is enabled.

The plan contains `new_nodes` in metres, `splits` identifying the original shell connectivity and two ordered child shells, and `connectors` with ordered nodes, host modulus input `penalty_kPa`, and a `wall-slab` or `wall-corner` type. Child shells reuse the original parent section and its selected limit-state stiffness. The assembly assigns the original model's distributed mass and gravity loads. New wall-return nodes have zero added mass.

Check the source geometry, supported load path, station inventory, node and shell connectivity, interpolation and connector actions independently before using a plan. Keep the original beam weight ledger, native assignment tables, and corrected clear lengths with their source EDB. Independently compare full 1D+1L gravity and verify the NBC Table 5-1 seismic mass. A matching base resultant establishes global weight reconciliation. Native constraint coefficients and reactions at individual foundations need a compatible recovery method. [NBC 105:2025, Table 3-1 and §5.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf)

The ESM metadata, MRSM case results and linear-history initial-state evidence record the actual plan digest. OpenSeesPy supports independent preliminary XY and YX workers in separate run directories through `preliminary_orientation`. Both completed histories and the swapped waveform identities must be verified before a paired comparison. Source data and solver files remain in their model-owned export.

## Inverted-V centre wall study

For declared lower grades, reconstruct only the expected changes to the parent M45 elastic properties in memory. The original parent digest, wall geometry, restraints and non-brace frame records must still match the derived trial. See the [trial assumptions and results](../../../../REPORTS/STUDIES/Market_sections/README.md).
