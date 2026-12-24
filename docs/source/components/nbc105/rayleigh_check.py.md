# Rayleigh period check

[Source](../../../../components/nbc105/rayleigh_check.py) · [Test](../../tests/test_rayleigh_check.py.md) · [My own checks](../../../programs/MY_OWN_CHECKS.md) · [Run all checks](../model/run_all_checks.py.md)

Solves one saved model on its own and writes the numbers behind the Rayleigh period, so the period can be checked by hand.

| Clause of NBC 105:2025 | Used for |
|---|---|
| §5.1.1, Eq. 5.1(1), printed p. 28 | T1 = 2π √( Σ Wi di² / (g Σ Fi di) ) |
| §5.1.2, printed p. 29 | Empirical period 0.075 / √Aw · H^0.75 of a concrete shear-wall building |
| §5.1.3, printed p. 30 | 1.25 × empirical |
| §5.1, printed p. 28 | The lesser of the two periods is used |

- **Wi** is the seismic weight of the floor, Table 5-1. **Fi** is the ESM storey force at the empirical period, as in the design run.
- **di** is the elastic displacement of the centre of mass, first order, on the ULS or SLS stiffness. The clause says "ignoring the effects of torsion", so every floor is held against twist. The base reaction must balance the storey forces.
- The design run lets the floors twist. In M3 and M6, 24 December 2026, both ways give the same period to four decimals and the same base shear.

```powershell
python -m components.nbc105.rayleigh_check "<export>" "<another export>" --state ULS SLS
```

Without `--state` it checks every limit state the model holds. `--site` takes the same file as [Run all checks](../model/run_all_checks.py.md). Without it the last entered values are used, then those of the storey study.

| File | Content |
|---|---|
| `Rayleigh_<state>.xlsx` | One sheet per direction. Column B holds formulas and column C the values of this program |
| `Rayleigh_<state>_<axis>.csv` | Floor table. The NBC 105 §5 window can load it |
| `Rayleigh_Check.json` | All values, the clauses and the model identity |

The newest saved ESM run of the same model is compared. A difference above 0.1 % ends the check as failed. A match shows that the period follows the clause for this model. It is not design acceptance.

The [direct check of 24 December 2026](../../../../REVIEW_MAIN/02_ESM/20261224_RAYLEIGH_LUMPED_MASS_AND_MESH_DIRECT_CHECK.md) repeats all M0–M6 periods without project code and covers the lumped floor mass and the mesh.
