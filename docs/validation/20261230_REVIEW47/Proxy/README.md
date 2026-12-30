# Dedicated unloaded TBI check for A and B

The completed MRSM results use a gravity-preloaded state. The separate coupling-beam routine builds an unloaded domain, removes the gravity loads before eigenanalysis and reads each midspan shear under signed modal loads. Removing the spectrum scale from the saved MRSM forces cannot recover this other stiffness state. Keep the existing 96-mode MRSM checks and the proposed unloaded receipts separate.

The offline preflight verifies the model and configuration digests, 32-support baseline, 96-mode spectrum, local section rules, the 100 node-derived opening identities, hinge geometry, Fe550 and TBI settings. It does not call the solver.

From the local repository root, inspect each variant using the thesis Python environment.

```powershell
& D:/condaenvs/etabs_env312/python.exe -B -X utf8 ../outputs/Study47/Proxy/proxy47.py A
& D:/condaenvs/etabs_env312/python.exe -B -X utf8 ../outputs/Study47/Proxy/proxy47.py B
```

For a later isolated run, add `--resources` to inspect Windows ownership and current headroom. That option requires visibility of the actual dispatcher. Only `--launch` requests a solve. Run one variant at a time. The guard checks both pause markers, holds, the shared admission lock and three resource samples. It checks either the sole advancing M5 worker or an idle solver inventory. A separate outrigger trial, including T1, prevents admission. A change in workers, ownership or motion prevents admission.

The solver uses a temporary model copy within this folder. The script retains its one-time reservation, candidate on verification failure, or validated `ULS_TBI_<model>_<config>.json` and `Verified.json` under the variant folder here. It leaves the original project exports untouched. A reservation without a valid result requires investigation. Do not retry that attempt. A verified proxy is still separate from the pinching parameter assignment, nonlinear runtime checks and member acceptance.
