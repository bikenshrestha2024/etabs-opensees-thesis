# How to reconcile the two wall meshes

**The Depth650 runner now uses the scheduled end lengths. The projected split mesh remains a separate trial.** [Projection.csv](Projection.csv) checks the indexing and ownership needed by the model builder and recorders. [EndZones.csv](EndZones.csv) compares strip widths at 225 source piers in the common wall mesh. [Mapping.json](Mapping.json) binds the comparison to the M0 model, case register and project code.

## End zones

The single-panel case in the original static probes represents the earlier default. For Depth650_4000, `damped_outrigger.py` now calls `designed_boundary_manifest` using a model- and configuration-specific Fe550 schedule. Each end length must match 20% of the solid pier length under the project rule. The mapped intervals for all seven layouts match the DesignLength column. The all-end confinement option controls the material assigned to these strips.

The geometry refresh left the 225 rows and digest of [EndZones.csv](EndZones.csv) unchanged. [Schedule.json](Schedule.json) retains the earlier mapping digest and original source hashes alongside the refreshed mapping identity. [Run.json](Run.json) references the original assembly source in the M0 export. The current assembly passes a demand path to the nonlinear hinge builder. The isolated probes used elastic coupling beams. No structural tests were repeated during this refresh.

| Solid pier | Pier-storeys per model | One panel at each end | Design length at each end |
|---|---:|---:|---:|
| 2 m | 100 | 400 mm | 400 mm |
| 4 m | 50 | 400 mm | 800 mm |
| 6 m | 75 | 1,200 mm | 1,200 mm |

Using `nbc_boundary_manifest` in the numerical trial recovers the geometry of the design lengths. This increases original wall panels with assigned boundary strips from 750 to 1,150 and end-zone face area from 1,195.20 to 1,354.56 m² over all 25 storeys. Each of the two 4 m piers per level gains 400 mm at each end. The extra 159.36 m² equals 2 × 2 × 0.4 × 99.6. Storeys 13 and 25 are 3.8 m high. The other 23 are 4 m. [NBC 105:2025 Annex A §5.3(1)–(2), printed p. 78](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=101) gives stress triggers using gross properties and a length of 0.2 times the wall length. Taking each solid pier as that length is the design script’s interpretation. A separate review is needed for wall-line classification and the stress check with net concrete and P36. The material effect depends on which piers have different boundary reinforcement or confinement. Final bar positions, physical cover and ties remain separate.

## Cover and confinement

The projection corrects the in-plane **length** of the end strips. The trial keeps the material logic in `designed_reinforcement.DesignedModel.walls`. It converts gross reinforcement ratios by 600/564, preserving bar area while the central 36 mm plate displaces concrete. Its `wall_end_core` calculation uses 40 mm cover and a single hoop envelope across the 600 mm section. The resulting confined law is assigned to the full end strip. The two 282 mm leaves and their individual cover layers are not represented as separate confined cores and unconfined cover. Neither a hoop crossing the plate nor a tie detail connecting the separate leaves has been verified. Correct end length and matched panel nodes therefore leave a physical confinement assumption to resolve.

## Why the elastic option alone fails

The ordinary nonlinear builder disables `elastic_wall_edge_plan`. The existing `apply_elastic_wall_edges` explicitly builds ShellMITC4 children. Invoking this function directly after installing nonlinear wall panels would remove 200 E_SFI_MVLEM_3D elements. A concrete-only split also leaves the plate on different nodes.

Three failures were reproduced in memory for every layout.

* `wall_coupling_checks.shell_tags` discards 400 wall elements if given split element lists against the unsplit source. Its count check rejects every affected central wall object.
* Redetecting physical pier extents from the split mesh produces 25 extra pier IDs. The two child rows must share one original storey and schedule.
* Simply appending 200 sequential element tags collides with 100 reserved link tags. Use the explicit plan tags. The elastic second-web offset also fails a one-index-per-plate lookup in `PierForces`.

## Tested projection and production changes still required

1. Verify the case pair, physical-32 restraints, selected wall material, signed off bar schedule, active plate basis and matching geometry digest before loading. Reserve the 175 generated nodes in the coupling-beam allocator. Explicitly reject simultaneous independent corner-transfer options.
2. Keep source geometry and load records immutable. Derive an in-memory view with the lower child at its source index, an appended logical index for the upper child and an explicit owner map. Carry both physical source tags and solver tags. Each child must inherit its parent's width strips, web and end material assignments and 564 mm net concrete option. Use each child’s ordered nodes, height and area. Lower and upper heights are 2.3 m and 1.5 m in the two shortened storeys, 2.5 m and 1.5 m elsewhere. The projection preserves 3,386.4 m² of wall face, 225 pier IDs and 100 openings.
3. Select the verified design end lengths. On the projected view 1,200 of 3,400 panels contain end-zone strips. End-zone face area remains 1,354.56 m². Install both children as E_SFI_MVLEM_3D and place one matching nonlinear P36 shell per physical panel. Keep the source nodal load and mass vectors and diaphragm and support records unchanged. Apply only the 1,200 verified translation links from the original edge plan, using its existing penalty and ordered nodes. Do not run the elastic shell replacement routine on a nonlinear domain.
4. Pass the same view, solver tags and owner map to whole-wall checks, steel-plate lookup, material states, damping and energy tracking, force cuts, peak recorders and deformation recovery. In particular preserve the child height in `record_demands.wall_shear_angles` and use both web elements across both cut rows. `projection.py` exercises the current shell-tag reader using the projected view, confirms one-to-one ownership and checks for tag collisions. It does not install new production recorders.
5. Verify the complete domain for connector collisions, load and mass identity, coupled wall and plate action, force and moment closure, all 32 support reactions and sensitivity at matched cuts and levels. Recheck preloaded modal response, targeted force-controlled probes and state recording. These full-domain tests remain open. Shared kinematics cannot establish physical interface capacity.

## Reproduce

From the repository root, follow the [main note](README.md#reproduce) through `verify.py`. Then run `projection.py`, `upper.py` and `mapping.py --schedule` with `python -B ../outputs/Depth650_4000/Interface/` followed by the script name. Run `confirm.py` and `summary.py` in the same way. The option `--schedule` requires all seven release markers and a matching common Fe550 schedule. Omitting it limits the mapping step to geometry. The full sequence includes 28 first-storey and eight upper-storey elastic tests. The nonlinear wall comparison adds eight first-storey tests with two mesh and two boundary choices plus eight upper-storey tests using the design end lengths. Its wall materials use the project [PEER 2015/12](https://peer.berkeley.edu/publications/2015-12) shape transfer and the [E-SFI-MVLEM-3D formulation](https://doi.org/10.1016/j.engstruct.2023.116700). Frames and coupling beams stay elastic for this test. No seismic record, preload or global nonlinear solution is involved.
