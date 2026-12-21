# M6 force transfer, storey stiffness and dynamic secants

[Source](stiffness_review.py) · [Tests](../../tests/test_stiffness_review.py) · [Tangent checks](phase_tangent.py.md) · [Motion receipt](modal_sensitivity.py.md)

Run `python -B -m tools.kobe_recovery.stiffness_review` from the private One_Metre folder with the current repository on PYTHONPATH. The command checks the selected M6 inverted V schedule, static capture, matrices, base transfer and response histories. It repeats the two nominal reduced Kobe solves. It atomically replaces only `Joint_Review/Consistency/NodePhases/Stiffness_review.json`. No case inputs or solver settings change.

## Which new checks apply?

| Upstream feature | Application to this M6 case |
|---|---|
| [39, nodal transfer](../../docs/source/components/validation/nodal_transfer.py.md) | Recover element end actions, applied loads and reactions at the frozen seismic preload. Check free degrees of freedom and rigid floor transfer. A count of 57 nodes with at least one fixed direction includes 25 partially restrained floor masters. There are 32 physical supports. Discard the generic base rigid-link estimate and apply the case's virtual-work operators to the 23 base stations. Never apply a static equilibrium function to a dynamic snapshot without inertia and damping. |
| [40, reference loading](../../docs/source/components/validation/stiffness_sensitivity.py.md) | Use the mass-height reference shape and reference fraction on the saved tangent. Each master reports zero native nodal mass. That would invoke the generic 100 kN height-only fallback. The transformed matrix retains its attached masses. The standard unloaded model and elastic modifier sweep would change this case. No wall or frame properties are overridden. |
| [41, storey profile](../../docs/source/components/validation/storey_stiffness_profile.py.md) | Apply the existing NBC 105:2025 §5.4.1.2 diagnostic to each ordered storey profile. Check the ratio to the storey above and the ratio to the mean of three storeys above where available. The roof lacks a storey above. This does not verify lateral strength. |
| [42, half cycles](../../docs/source/components/validation/stiffness_history.py.md) | Read the finest signed reduced-model time series at all three coefficient settings. Reverse the sign of the projected base reaction to obtain the opposing action. Convert roof mm to m. Use the upstream reversal threshold and the first confirmed half cycle as reference. |
| [43, layouts](../../docs/programs/FVD_LAYOUT_STUDY.md) | Keep the selected common inverted V schedule. No replacement brace-role overrides are generated or enabled. |

## Reproducing the static screen

Use the same seismic gravity state for all four perturbations. The full 1.0D + 1.0L benchmark is separate. For each horizontal axis select the independent master translations, then repeat with the independent wall translations included. Let `r` be a vector of ones on the selected equations and zeros elsewhere. Let `h` hold the corresponding heights in metres. Scale `M h` to a total horizontal action of 1% of `g rᵀ M r`. The transformed system preserves any coupled rotational terms. Solve `K Δu = F` by diagonal congruence and sparse LU, checking the residual in original coordinates. Sum loads strictly above each storey base, then divide by the difference of the adjacent floor translations. A nonpositive increment stops this screen.

On this capture, diaphragm translations represent 25,131.99 t and the distributed choice represents 29,427.99 t. The two reference loads therefore differ. The smallest ratios across the four screens were 0.8853 for X at storey 12 against the storey above and 0.9780 for X at storey 11 against three above. Neither tripped the respective 0.70 and 0.80 screens. These results do not resolve conditioning or high-drift behaviour. See the Department of Urban Development and Building Construction, *NBC 105:2025 Seismic Design of Buildings in Nepal*, §5.4.1.2, printed p. 33, and the OpenSeesPy [rigid diaphragm](https://openseespydoc.readthedocs.io/en/latest/src/rigidDiaphragm.html) and [modal mass](https://openseespydoc.readthedocs.io/en/latest/src/modalProperties.html) documentation.

## What a negative dynamic secant means here

The 96-mode model holds structural modes elastic and solves the nonlinear dampers. After reproducing roof translation, base reaction and all 40 signed damper forces, split the existing [response projection](layout_screen.py) into the modal spring with largest absolute participation in that direction, other springs, modal damping and device terms. Take each force change across the same two turning points and divide by the same roof displacement change. Their sum must recover the total secant. This is a decomposition of one response. It does not solve four separate structures.

For the Y component of nominal Kobe YX, the 4.74–5.70 s secant is −121,245 kN/m. The first-mode spring contributes +66,875, the other modal springs −182,031, modal damping +874 and dampers −6,963 kN/m. Higher modes dominate that projection. Its sign cannot establish a negative structural tangent or physical instability. Likewise the integral of opposing base action against roof translation is not device energy. Check actual element histories and full dynamic equilibrium separately.
