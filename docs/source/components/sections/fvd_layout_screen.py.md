# fvd_layout_screen.py — elastic modal screen of FVD layouts

[REF L010 Korkmaz and Kircil 2026 doi:10.3390/buildings16040711]

[`fvd_layout_screen.py`](../../../../components/sections/fvd_layout_screen.py) ranks the layouts of
[fvd_layout_study](fvd_layout_study.py.md) by their added damping ratio before any NLTHA.

## Steps for each layout

1. **Damper braces softened.** A Maxwell damper carries no static stiffness. The layout's braces get
   `E × 1e-6` through OpenSees parameters, using the same `Parameters` class as launcher 40. Every other brace
   stays as built. Values are restored after each layout and the parameters are removed at the end. A brace whose
   element does not accept `E` is listed in `not_softened`, and the row says so.
2. **Modes.** Eigen analysis through `stiffness_sensitivity.periods` (launcher 40). For each direction, the mode with the largest
   effective mass in that direction, `Γ² Σ m φ²`, is used. The bare-model period (all braces as built) is reported
   beside it.
3. **Scaling.** The mode shape is scaled so that the roof diaphragm master moves the given amplitude in that
   direction. The same amplitude is used for every layout.
4. **Device deformation.** The modal relative displacement of the two end nodes, projected on the chord.
5. **Energy per cycle.**
   * Pure dashpot: `Cd ω^α u^(1+α) · 2√π Γ((α+2)/2) / Γ((α+3)/2)` (`devices.fvd_harmonic_energy_coefficient`).
   * Finite-K Maxwell: the existing `devices.maxwell_harmonic_cycle` (L010 Eq. 5, Sec. 3.1, Eq. 6), through
     `MaxwellTable`.
6. **Added damping.** `ξ = Σ W_j / (4π E_s)`, with `E_s = ½ ω² Σ m φ²` (after scaling). This is the energy relation
   already used by `devices.size_fvd_harmonic_coefficient`.

## MaxwellTable

With `x = u ξ` and `t = τ/ω`, the Maxwell equation `K(u − x) = Cd |ẋ|^α sgn(ẋ)` becomes
`sin τ − ξ = β |ξ'|^α sgn(ξ')`, with `β = Cd ω^α u^(α−1) / K`. So three ratios depend on β and α only:

* cycle heat over the pure-dashpot energy;
* peak force over `Cd (ω u)^α`;
* peak dashpot stroke over `u`.

The table solves the cycle once per α at 121 values of β (10⁻³ to 10³, about two minutes) and interpolates in
log(ratio) against log(β). Checks:

* Two very different devices with the same β gave the same ratios, to 10⁻¹³.
* For α = 1 the table matches the closed form `1/(1+β²)` for heat and `1/√(1+β²)` for force (test).
* At 12 random devices (α = 0.5) the interpolated heat and force were within 0.26% of direct solves.
* Below β = 10⁻³ the ratios are 1. Above 10³ the end values (near zero) are used and the row is flagged
  `SPRING-DOMINATED`.

## Checks in the tests

* One storey with one linear dashpot diagonal: ξ equals the hand value `c cos²θ / (2 m ω)` to 10⁻⁹. The finite-K
  value with a stiff spring agrees to 10⁻⁴.
* Three-storey fixture:
  * softening raises the period;
  * the model is restored afterwards;
  * Maxwell ξ never exceeds the dashpot ξ;
  * on `EQUAL_TOTAL` the device set's own layout gives the same ξ as on `SAME_DEVICE`.

## Limits

* One elastic mode per direction. Modes do not interact, and higher modes are not covered.
* The structure is elastic.
* ξ depends on the roof amplitude when α < 1. Use the elastic roof displacement of the design run (launchers 23 or
  24) or the device set's own screen.
* Peak force and stroke are harmonic screen values. They are not a capacity check.
* Diagnostic ranking, not acceptance. NLTHA of the chosen layouts decides.
