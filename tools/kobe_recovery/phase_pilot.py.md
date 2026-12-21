# Direct M6 pilot evidence by phase

[Reader](phase_pilot.py) · [Tests](../../tests/test_phase_pilot.py) · [Node identities](phase_incidence.py.md) · [Interactive report](interface_review.py.md) · [Preload stiffness](phase_tangent.py.md)

## Reproduce a snapshot

From One_Metre, point `--pilot-pair` to the exact common inverted V verification run. Use the checkout on PYTHONPATH. No solver starts. With two active workers on the laptop use sequential MKL and one BLAS thread. The two reports below consume the seismic preload capture. Preserve the full 1D+1L benchmark separately.

```powershell
python -B -m tools.kobe_recovery.phase_tangent
python -B -m tools.kobe_recovery.interface_review --pilot-pair $pair
```

Here `$pair` is the selected `Fitted_Kobe/Inverted/Verification/<runtime>/Adaptive_700/Cube` directory. Both the XY and YX subdirectories must be present. The writer replaces the offline Interface.html and Interface.json after validating the inputs. Running without a pair produces the historical comparison and the three preload phases only. See the live monitor for subsequent accepted steps. Set M6_PHASE_CUBE to the same path to enable private tests.

## What each phase measures

1. **Openings.** Require the exact perimeter, beam, spring and wall incidence. Match all 100 initial shear, slip and tangent responses to the captured gravity state, including tag and spring-side endpoint. Equal tag counts can conceal a different beam release. Preserve signed shear at the largest absolute peak per opening. Count distinct springs that ever reached zero tangent and the maximum simultaneous count separately. A zero spring tangent on a plateau can coexist with positive stiffness elsewhere. Check [native tangent conventions](m6_opening_history.py.md) and the [opening response reader](m6_header_records.py.md) for units, reversal and integrated work.
2. **Walls.** Require the union of the wall and header node maps. Check every accepted subdivision against both scan histories. The [wall scanner](wall_scan.py.md) keeps its 1e−7 kPa repeatability threshold at identical strain. The report gives the actual measured difference and requires unchanged coupling responses. The separate reaction screen covers 3,900 free nodes. Reaction forces on supported or constrained degrees of freedom can be physical transfer actions.
3. **Building.** Reconstruct 25 floor histories, drift and the 32-support resultant using the [building reader](m6_building_records.py.md). Recheck all positive-step [iteration and equation gauges](m6_gauge_records.py.md). Require zero ambiguous, unclassified and failed-query counts. Check both norm limits and the vertical projection and free residual at 4860. Mixed force and moment norms have no single physical unit. Full-member same-state checks cover the preload and separate 0.03 s snapshots. A successful pilot cannot supply unrecorded material histories or high-drift matrix eigenvalues.

Each column ends at its own accepted time. A common response comparison must use matching clocks. A snapshot can include gravity and every subdivision without reaching the seven-second pilot target or the full 40.94 s Kobe motion. A failed worker, evidence mismatch or incomplete sample blocks this publication. The reader never launches M0–M6.

## Why the floor connection matters

All 100 upper arms in this gravity capture rise 0.75 m to floor nodes constrained in UX, UY and RZ. The global vertical member axis and the in-plane horizontal restraint allow a moment at the spring-side beam station. Verify all six end resultants including the lever arm. The direct joint recorder supplies the arm histories for 463 and 474 only. Keep the signed horizontal force at the instant of peak absolute My. The spring records at 462 and 710 measure vertical shear and slip, which cannot identify the instantaneous horizontal arm forces. At gravity those two arms each carry approximately −124.39 kN in X and −93.31 kN·m about Y at the lower end. These are model actions.

See David Naish, Andy Fry, Ron Klemencic and John Wallace (2013), [Reinforced Concrete Coupling Beams—Part II: Modeling](https://doi.org/10.14359/51686161), ACI Structural Journal 110(6), pp. 1067–1076, for the coupling-beam modeling basis. The [OpenSees 3D elasticBeamColumn options](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/elasticBeamColumn.html) define release code 3 at both member ends. The [midpoint proposal](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pull/796) concerns a different assembly. No paper or solver switch establishes the appropriate restraint for the actual slab. Check the modeled force path against the intended detailing and regenerate the equilibrium state and histories for any changed connection.
