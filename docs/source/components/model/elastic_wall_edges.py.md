# Elastic wall-edge replay

`apply_elastic_wall_edges` installs a reviewed connector and wall-return mesh inventory in a fresh elastic OpenSees domain. The config embeds the inventory, so changing it changes the assembled config and model fingerprints. `geometry_sha256` binds the plan to the same structural coordinates and connectivity. The assembly requires the 32 physical foundations when the plan is enabled.

The plan contains `new_nodes` in metres, `splits` identifying the original shell connectivity and two ordered child shells, and `connectors` with ordered nodes, host modulus input `penalty_kPa`, and a `wall-slab` or `wall-corner` type. Child shells reuse the original parent section and its selected limit-state stiffness. The assembly assigns the original model's distributed mass and gravity loads. New wall-return nodes have zero added mass.

Check the source geometry, supported load path, station inventory, node and shell connectivity, interpolation and connector actions independently before using a plan. Keep the original beam weight ledger, native assignment tables, and corrected clear lengths with their source EDB. Independently compare full 1D+1L gravity and verify the NBC Table 5-1 seismic mass. A matching base resultant establishes global weight reconciliation. Native constraint coefficients and reactions at individual foundations need a compatible recovery method. [NBC 105:2025, Table 3-1 and §5.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf)

The ESM metadata, MRSM case results and linear-history initial-state evidence record the actual plan digest. OpenSeesPy supports independent preliminary XY and YX workers in separate run directories through `preliminary_orientation`. Both completed histories and the swapped waveform identities must be verified before a paired comparison. Source data and solver files remain in their model-owned export.

## Outrigger layouts

Solver tags for shells follow the frame records. Adding or removing braces shifts every shell and connector tag in the plan by the same amount, so M0 to M6 failed the geometry check with their parent's plan. `plan_for_model` opens the parent named in `outrigger_layout`, checks its recorded hash and calls `rebind_plan`. Nodes, shells, supports, diaphragms, beams and columns must equal the parent. Only braces may differ. The report then records both geometry digests. Any other difference still stops the build.
