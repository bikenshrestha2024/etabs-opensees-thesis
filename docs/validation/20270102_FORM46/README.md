# Form 46 nonlinear acceptance review

[Monitor guide](../../programs/MAIN_NLTHA_RUN.md) · [Excel and Word](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/NLTHA_ACCEPTANCE) · [Detailed pages](../20261231_FINAL_RUNS/README.md) · [Current bars](../20261231_BEAM_BARS/Tables) · [Member drawings](../20261231_MEMBER_DETAILS/README.md)

## Edition and coordination

The 2 January 2027 edition reads 41 published short ULS windows through `945cc5a61`. The [shared coordination request](https://github.com/bikenshrestha2024/etabs-opensees-thesis/issues/75#issuecomment-8305282965) and direct handoff with Claude identified the bar tables and project decision rules. The sizes, bars, strength laws, worker inputs, limits and publisher remain unchanged. The 34 queue windows include M3 and M5 Hector Mine YX part 1. Seven original critical intervals are outside that queue. Form 47 retains its dated 39-window report.

The prepared versions of both reinforcement schedules match the corresponding frame map, sections, net walls and coupling details in all seven layouts. The saved file checks distinguish three histories.

| Installed schedule | Windows | Highest project D/C | Source |
|---|---:|---:|---|
| Original four-leg zones | 7 | 0.87665 | 28 beams with four vertical Ø16 legs in 84 storey 13 zones. Only the section ID and this leg count differ from the next version. |
| Earlier six-leg baseline | 12 | 0.85349 | 20261230_FINAL_SIZES, table digest starting 5d11e403 |
| Latest line bars | 22 | 0.82374 | 20261231_BEAM_BARS, table digest starting 73f67f23 |

The counts do not establish the effect of a reinforcement change. The motions differ. The earlier filter contains the first two groups. Installed schedule identifies the exact hashes, while the four detailing tables are the current design. A changed section ID by itself does not measure a change in strength. The 28 middle zones at S13 use twelve 6×6 Ø16 sets at 100 mm and sixteen 8×6 Ø12 sets at 75 mm. Both provide the same vertical area per metre. Review buildability of the 14 column cages with 44Ø40 and 12Ø36 and Ø10 hoops at 60 mm. The other 436 columns have Ø12 hoops at 75 mm. Verify the actual wall-end ties, both curtains, cover at crossings, and congestion through openings and receivers.

## Meaning of a check

All 990 project checks are inside their limits. Of these, 759 reproduce the division at the reported precision and 231 rely on summary values. Reproducing a ratio does not independently validate the resistance. The 34 detailed pages contain 222 supplementary comparisons above one. The Decided by entry points to a run-level action. Its peak need not be at the same time or location as the review item.

- Keep M45 as 45 MPa cube grade throughout. The model uses 36 MPa unconfined cylinder strength for frame cover and the wall web basis. Check confined core strains and biaxial column action with the assigned laws. The standalone column 0.80 P0 check uses 36 MPa with Fe550. The governing reported axial ratio is 0.79145. No confinement increment was added to shear. All 8,957 confined layout records have a cutoff after the peak. The 82 web records remain separate.
- The project pier comparison is 0.85349 on the plate alone. The RC and jamb-link residual comparison reaches 0.75871. Never add the two capacities. The independent net RC reference uses 0.8 L (600 − t) × 0.62√45 / 1,000 kN with L and t in mm. Of 9,225 pier windows, 1,001 exceed that reference. M3 Gorkha XY reaches 1.70484. Keep concrete, link and steel force histories concurrent.
- The plate strain ratio is 0.40705. The separate interaction check uses the saved rectangular plate expression M/Mp + (N/Np)² with shear-reduced strength and the shear branch at 1.1 Fy. It reaches 1.21644 and exceeds one in 23 pier windows. Verify local yielding, out-of-plane restraint, studs, splices, welds, collectors and anchorage. The saved required thickness is a mathematical reference only. No resizing or force redistribution is applied.
- Rotation reaches 14.22664 / 35 mrad = 0.40648. The review uses D = |V| + 2|Mmid|/L + |N|tanθ at the same recorded sample with L = 2 m. Its nominal ratio reaches 1.31178. This 4,100-row sensitivity is separate from the diagonal shear equation in Annex A §5.5. Only sampled beam states are available. All outer projections fit 1,920 mm. For S18–24 the Ø36 development estimate is 2,138.4 mm along the bar but 1,918.77 mm in outer projection. Verify the actual anchorage, clearances and the extrapolation beyond Fe500 in Table 4.3.
- Inspect three M1 cover crossings, bar restraint, plastic rotations, joint shear and post-buckling receiver actions. Brace force reaches 8,570.63 kN tension and 8,321.05 kN compression. Connection capacity and the manufacturer's FVD test envelope remain open. Force and travel checks use assumed 3,000 kN and ±125 mm limits. The terminal speed includes spring motion. The dashpot speed is inferred from the force law.
- The saved clocks contain 103,760 accepted states. The review checks simultaneous horizontal commands, supports, 90% modal mass, time step, damping assignment, floor acceleration, twist, drift, device demand and energy closure. The available time-step bound uses a global period. A separate diagnostic uses the largest translational mass increment for each axis. Confirm directional periods, full-duration input, scaling, gravity effects, P–Δ, degradation, damping and settled drift. No suite statistic or engineering approval follows from partial windows.

## Reproduction

Use [collect_saved.py](collect_saved.py) only on closed, verified copies of both archives corresponding to this edition. Its arguments are the T3 root and a separate staging folder. It verifies the original seven member streams and uses the hash-checked [queue evidence](../20261231_FINAL_RUNS/Evidence). Review the produced manifest against the published summaries and the installed design files. [office46.py](office46.py) takes an output folder and validates the edition before exporting. New windows stay pending in the decision tab until a new review is published. Missing or changed evidence cannot silently become a pass.

See [NBC 105:2025 §9.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=69), [Annex A §5.5](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=102), [PEER TBI Appendix E](https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf#page=144), [Naish et al.](https://doi.org/10.14359/51686161), [OpenSeesPy Maxwell model](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) and the [project's action references](../../../components/validation/check_sources.py).
