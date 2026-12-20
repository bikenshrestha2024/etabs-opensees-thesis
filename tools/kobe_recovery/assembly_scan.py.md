# Check every wall layer and coupling connection

[Implementation](assembly_scan.py) · [Wall channels](wall_scan.py.md) · [Coupling checks](coupling_scan.py.md) · [Tests](../../tests/test_assembly_scan.py)

At gravity and after each accepted subdivision the recorder snapshots all cached shell layers before querying any coupling element force. It repeats those queries after the existing recorder assembles reactions. The unchanged clock and displacements distinguish a force refresh from a step to a new deformation. A wall stress belongs to an integration point and layer. Scan_Nodes.csv lists incident panels and openings so boundary, restrained, and shared nodes remain searchable. There are 4,662 wall nodes, 1,000 coupling nodes, 600 overlaps and 5,062 distinct nodes.

Each wall observation comprises 4,250 × 4 × 7 = 119,000 pairs of five-component strain and stress vectors. Each opening contains two beam halves, six offset links and a six-channel spring. Zero-length spring forces and moments have generalized units. No concrete stress is inferred from a beam end force. See OpenSeesPy [element responses, §6.7](https://openseespydoc.readthedocs.io/en/latest/src/eleResponse.html) and [dynamic reactions, §7.7](https://openseespydoc.readthedocs.io/en/latest/src/reactions.html).

The tower retains its additional dynamic check on unrestrained wall and opening equations. Restrained reactions need not vanish. The recorder writes Wall_Scan.csv and Coupling_Scan.csv and retains changed-node or event details. A failed refresh stops the worker for review. A new accepted step cannot erase that failure. Verification requires matching clocks including gravity and all intermediate solves. The core-only test has a separate boundary condition and [separate evidence](core_probe.py.md).
