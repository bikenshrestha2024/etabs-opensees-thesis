# Checking neighbouring storeys

Run `python <tools>/m6_storey15.py 15 15 15 all 1` in the staged One_Metre directory with the original edge_history.py. Each call uses an independent OpenSees process. The first number selects the east wall geometry and materials. The second selects the gravity ledger for the axial proxy. The third supplies the committed rigid-floor history. Select all, x, y, rz or translations to replace specific movements on matching clocks. The last number is the temporal subdivision (1 or 2). Use `--attempt 2` for an independent repeat.

For each time step use levels 14, 15, 16 with matching load and motion. Keep the storey 15 pier for four further runs, replacing only the load or only the motion from each adjacent storey. The output includes the model and motion hashes, load ledger digest, rejected increments, gross-force stop status and individual histories. Do not infer demand from the gross-force guard row.

For core-only sensitivity use [m6_jambs.run_one](m6_jambs.py) in fresh processes with case YX, side True, level/node 14/19585, 15/19579, 16/19573, target 2.90, each split, fit core, repeat 1. Verify matching model and motion hashes before comparing against originals. See [results](m6_opening_study.md).
