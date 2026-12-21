# 39_NODAL_TRANSFER.py

[`39_NODAL_TRANSFER.py`](../../39_NODAL_TRANSFER.py) is the numbered launcher for the node-to-node and
element-to-element transfer check. It builds the main model from an assembled export (`--export`, always with the
builder's gravity preload) or reads a saved snapshot (`--snapshot` with `--out`), runs
[`nodal_transfer.analyse`](components/validation/nodal_transfer.py.md) and writes the Word, Excel, PNG, CSV and JSON
outputs. A run under an export is recorded as `COMPLETED_SOLVER_ONLY`; that status says the diagnostic finished, not
that the model is accepted. Guide: [NODAL_TRANSFER.md](../programs/NODAL_TRANSFER.md).
