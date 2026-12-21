# Isolated native solver experiments

The [tower interface test](interface_cut.py.md) runs as `interface_cut` under
the same isolated binary and two digest checks. Its prescribed motions are
for the storey 13 subassembly only.

Start in the private `One_Metre` directory with the pinned [worker environment](layout_native.py.md). Verify the ZIP digest against the GitHub artifact receipt. Extract into a new directory. Retain COPYRIGHT and REVISION. Read the two individual hashes from the trusted [build log](wall_source.py.md) separately. The first argument is the directory containing REVISION and bin. Each command uses a new Windows Python 3.12 process. The extension uses the stable Python ABI. The worker loads only the specified module and accompanying OpenMP library after digest checks. It verifies that OpenSeesPy is calling that module. Nothing is installed.

```powershell
$runtime = @('-B','-u','-m','tools.kobe_recovery.wall_runtime',$root,$pydHash,$ompHash)
python @runtime wall_replay . --expect restored --out $quad
python @runtime m6_joint_reform --direct $direct --worker-repo $env:KOBE_WORKER_REPO --reference $prior --out $reaction
python @runtime m6_joint_reform --direct $direct --worker-repo $env:KOBE_WORKER_REPO --reference $prior --out $force --forces-first
python @runtime m6_joint_inertia --direct $direct --worker-repo $env:KOBE_WORKER_REPO --out $mass
python @runtime layout_native --check-all
```

Use separate empty destinations for every test. The two query orders must reach the same stations. Inspect the final unbalanced components as well as the solver norms. A failed fixed schedule remains a failure even when a separate adaptive search finds a way through. The independent [replay](m6_joint_inertia.py.md) checks every state on a fresh domain. Then use [bounded tower pilots](layout_native.py.md) for response and cost. Retain the original solver and its evidence. A diagnostic binary must stay isolated from the default batch.

## OpenMP initialization

The first full inventory XY pilot stopped at OpenMP error 15 after gravity and before the first accepted transient step. The research launcher selects sequential MKL before NumPy loads, leaving the verified Intel OpenMP runtime with OpenSees. Do not enable the duplicate-library override. The launcher rejects that workaround and already imported NumPy. Fresh XY and YX processes completed three 10 ms steps with exact agreement at all 18 recorded control channels. This environment change is confined to the research process.

The same verified launcher accepts the [opening reversal study](opening_reversal.py.md) for local diagnostics. It never installs the adapter into a tower worker.

The isolated module list also includes [nodal_phases](nodal_phases.py.md), [joint_condition](joint_condition.py.md), [damped_cut](damped_cut.py.md) and [tower_steps](tower_steps.py.md). Keep the runtime identity and OpenMP safeguards for all four.
