# Shared connection evidence

Run `python m6_joint_checks.py M6_Edge_Kobe` from the private One_Metre directory after the shared gravity, 96-mode coupling and replacement sizing studies pass. The command creates a new `Load_Path/SharedPair` tree and refuses reuse. The benchmark and source receipts must agree with the selected trial. Use a fresh folder for a new revision.

The builder calls `verify_revision` before assembling the shared variant. Geometry alone cannot distinguish the two connection schemes. The check includes attachment identity, header inventory, gravity, modal demand, benchmark and trial hashes. The recorder stores signed force and moment peaks with their independent equation owner and DOF. It saves all six resisting components at each monitored end on every committed earthquake step. Check [member end transfer](m6_end_transfer.py.md) before interpreting projected link loads.
