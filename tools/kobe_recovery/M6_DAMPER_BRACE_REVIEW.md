# M6 Direct | Diagonal dampers, steel braces and inherent damping

**Thesis finding.** M6 models diagonal fluid viscous dampers (FVDs) between the core and perimeter columns at two levels. Each damper replaces one truss diagonal. A comparison with the all-steel structure therefore changes both the structural load path and energy dissipation. Attribute the observed change to the complete replacement scheme unless an additional control isolates the effect of removing the steel.

This review covers the shared-node, 25-storey M6 Direct research model, in kN, m and s. It uses the implementation, the recorded Direct XY and YX setup and published research. No new analysis was run. The earlier YX case used different header connections. Keep its results separate. See the [Direct driver](m6_direct_trial.py), [assembly checks](history.py) and [gravity and mass review](m6_opening_study.md).

## Physical load path

| Storey | X links | Y links | Remaining steel |
|---|---|---|---|
| 13 | Group C, 8 | Group D, 12 | 36 belt diagonals |
| 25 | Group E, 8 | Group F, 12 | 36 cap diagonals |

Each level has two opposed diagonals per selected bay. X links occupy B–C and F–G on lines 3 and 4. Y links occupy 2–3 and 4–5 on lines C, D and F. These are the [native coordinates](m6_level_layout.py), including the storey 13 outrigger positions and corresponding roof cap positions. The [replacement procedure](../../components/nonlinear_time_history/taylor_native_research.py#L101-L118) checks the ordered nodes, removes the host element and installs the device on the same tag. The [assembled inventory](m6_diagonal_paths.py#L473-L486) distinguishes 40 links from 72 retained trusses. There is no parallel steel bar at a replaced position.

The [element definition](../../components/sections/devices.py#L69-L90) uses only local direction 1 of a finite-length [twoNodeLink](https://openseespydoc.readthedocs.io/en/latest/src/twoNodeLink.html). Its original axis spans 6.0 m in plan and rises 3.8 m over a 7.102112 m chord. For lower end i and upper end j, let Δ be the change from gravity of the j-minus-i displacement. In the corresponding X or Y plane,

```text
u_link = ±0.844819 Δhorizontal + 0.535052 Δvertical
```

The horizontal sign follows the ordered chord. Include diaphragm rotation at the endpoints. A 3,000 kN axial force would resolve to magnitudes of about 2,534 kN horizontally and 1,605 kN vertically at either end. This is a geometric example. Member demand requires simultaneous signed forces at the actual joint. Opposed links need not have equal forces. The link has no transverse or bending material, separate gusset rotation, or explicit P–Δ moment option.

[Smith (2016), Fig. 1](https://global.ctbuh.org/resources/papers/download/2740-the-damped-outrigger-design-and-implementation.pdf#page=2) describes an outrigger tip connected to a perimeter column through a damper. [Taylor’s outrigger guide](https://www.taylordevices.com/wp-content/uploads/Taylor-Devices_Damped-Outrigger-Design-Guide.pdf#page=2) treats differential vertical movement for wind. M6 also responds to interstorey drift, as expected for a [diagonal arrangement](https://www.taylordevices.com/products/fluid-viscous-damper/). A vertical tip device would require its own tip node, force path and stiffness model. Its stroke or optimum location cannot be transferred directly to M6.

## Device law and measurable quantities

All four installed groups use **K = 362,478.461 kN/m, Cd = 5,471 kN/(m/s)^0.40, α = 0.40 and zero gap**. The [installed-card check](history.py#L296-L308) follows the [shared sizing study](m6_shared_sizing.py.md). That 96-mode calculation evaluated both orientations and coefficient bounds of 85%, 100% and 115%. Group C originally used 6,283. The Direct trials use the revised nominal cards in physical coordinates. The sizing calculation and its constant modal damping are separate from Direct.

[OpenSees ViscousDamper](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html) places an elastic spring in series with a nonlinear dashpot. The [project definition](../../components/sections/devices.py#L23-L42) leaves internal integration at the [OpenSeesPy defaults](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html), Dormand–Prince 5(4), relative tolerance 10⁻⁶, absolute tolerance 10⁻¹⁰ and up to 15 internal halvings. [Akcelyan, Lignos and Hikino (2018)](https://infoscience.epfl.ch/entities/publication/2cb14813-1d52-42a2-8338-9aef52a236c4) describe algorithm validation against component and shake-table data. M6 still needs its own device calibration.

For the zero-force gravity reference, using metres and the signed native basic force F,

```text
F = Cd sign(v_piston) |v_piston|^α
u_piston = u_link − F/K
W_link = Σ ½(F_previous + F_current) Δu_link
U_spring = F²/(2K)
W_dashpot ≈ W_link − U_spring
```

At 3,000 kN the spring alone extends 8.28 mm. Compare piston travel with available stroke. The [native recorder](../../components/nonlinear_time_history/device_recording.py#L173-L189) measures relative link velocity. Piston velocity inferred by inverting the force law is a derived channel. Integrate every accepted subdivision and compare summed link work to the [native device energy](../../components/nonlinear_time_history/energy_balance.py#L157-L198). Avoid adding it again to the building balance. An open force–deformation path contains recoverable work.

The [40-link prescribed-motion replay](m6_fvd_clock.py.md) reproduced signed forces on the original shared XY clock through 2.80 s within 8 × 10⁻¹³ kN. This checks the implementation for those inputs. Preserve the recorder’s **UNVERIFIED** sign and **DEMAND_ONLY** qualification. Check ordered-end resisting vectors against basic force and distinguish their sign from the load exerted on the connection. The [member recorder](m6_member_history.py.md) can support that check in new trials. Historical missing member channels cannot be reconstructed from device peaks alone.

## Steel behavior and cyclic limits

The [research builder](../../components/model/assembly.py#L1937-L1943) uses one [corotTruss](https://openseespydoc.readthedocs.io/en/latest/src/corotTruss.html) per retained steel diagonal, with source area and [Steel01](https://openseespydoc.readthedocs.io/en/latest/src/steel01.html) bilinear kinematic hardening. The [research parameters](../../components/nonlinear_time_history/research_building_materials.py#L318-L327) use 345 MPa yield stress and a 0.01 post-yield stiffness ratio. The builder takes Young’s modulus from the source frame properties unless explicitly overridden. These are modeling inputs, pending project-specific coupon and connection evidence.

The truss follows a rotating chord and permits axial yielding in either direction. A single straight axial element cannot represent member bowing, flexural buckling, cyclic post-buckling deterioration, local tube-wall buckling, gusset deformation or fracture. Do not claim buckling-restrained brace performance. For compression-sensitive members, calibrate an imperfect corotational fibre beam-column model against reversed-cycle tests of similar section, slenderness and end restraint. Compare compression peaks, unloading, permanent deformation and loop area. Local buckling and fracture need additional evidence even in a fibre model. See [Uriz and Mahin, PEER 2008/08, ch. 4](https://peer.berkeley.edu/sites/default/files/web_peer808_uriz_patxi_uriz_stephen_a._mahin.pdf#page=102).

## Structural damping and numerical controls

Direct freezes the five-increment D + 0.30L preload of 290,018.695 kN. It uses three gravity-loaded eigenvalues for damping calibration. The recorded fundamental period is 2.142725 s. The two 2.5% anchors are 1.5T₁ and 0.25T₁, or 3.214088 s and 0.535681 s. [NIST GCR 17-917-46v3, Appendix B.4.7, p. B-18](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v3.pdf#page=100) uses these choices in an RC frame example. Their use in this coupled wall system is an assumption.

The Direct assembly records **αM = 0.08378097 s⁻¹** and **βKinit = 0.003653842 s**. Its `INITIAL_STIFFNESS_STRUCTURAL_REGIONS` method corresponds to Rayleigh argument order `(αM, 0, βKinit, 0)`. The [isolated pier control](m6_pier_dynamic.py#L208-L216) reads this basis from the building receipt and applies it to its smaller domain. The general [damping helper](../../components/nonlinear_time_history/damping_regions.py#L136-L168) instead assigns its stiffness coefficient to the committed slot. Use the Direct record when describing this run. [OpenSees distinguishes all three stiffness choices](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/damping/rayleigh.html).

The Direct region inventory excludes 40 links, 72 trusses, 100 zero-length springs and 600 rigid arms from structural stiffness damping. Connected mass nodes may still receive mass damping. There are 100 additional mass nodes outside the structural element set. See [region semantics](https://openseespydoc.readthedocs.io/en/latest/src/region.html) and the [element classifier](../../components/nonlinear_time_history/damping_regions.py#L92-L133).

For a proportional reference system the curve ζ(ω) = (αM/ω + βKinit ω)/2 gives **1.96% at T₁** and **11.55% at 0.10 s**. These illustrate frequency dependence. Regional exclusions, nonlinear response and the explicit dampers preclude treating those figures as measured modal damping. Compare Rayleigh work, accelerations, higher-mode forces and drift against a matched alternative damping model. [PEER 2020/01](https://peer.berkeley.edu/publications/2020-01) motivates this sensitivity with steel-frame results. It provides no M6-specific calibration.

The [Direct policy](m6_direct_trial.py) and [transient setup](../../components/nonlinear_time_history/runner_and_gui.py#L170-L204) use Transformation constraints, RCM, UmfPack, [Newmark average acceleration](https://openseespydoc.readthedocs.io/en/latest/src/newmark.html), Newton and [NormDispIncr](https://openseespydoc.readthedocs.io/en/latest/src/normDispIncr.html) at 10⁻⁷ with 24 iterations. Source intervals are 10 ms with [line search](https://openseespydoc.readthedocs.io/en/latest/src/newtonLineSearch.html) on subdivisions and up to seven building-level halvings. Keep the stricter 10⁻⁸/48 reference and optional 8/24 or 10/24 trials labelled separately. A displacement correction test cannot establish local force equilibrium. Keep [rejected corrections and rollback checks](m6_retry_audit.py) separate from accepted response and energy.

## Priorities before a design claim

1. **Verify geometry and mass.** [Taylor’s metric table, p. 1, row 20870](https://www.taylordevices.com/custom/pdf/brochures/Taylor%20Devices%20FVD%20Dimensions_Metric.pdf#page=1) lists 3,000 kN and ±125 mm. Its 1,575 mm clevis-to-base body weighs 975 kg. The remaining 5.527 m includes fittings. Confirm actual flexible extender length, connection compliance, clearance, extender buckling and installed mass. The [full-chord stiffness assumption](M6.md#damper-selection) and [457.414 kN original-brace weight proxy](m6_mass_inventory.py.md) need separate checks. Replace the proxy once in gravity and mass, then recheck reactions and modes.
2. **Qualify the complete assembly.** Obtain signed reversed-cycle force, stroke, velocity and work data at relevant amplitudes, rates, temperatures and repeated cycles. Fit K, Cd and α and check upper and lower properties, pins, gussets, anchors and core transfer. The catalogue dimensions alone cannot substantiate those properties. [Taylor’s testing discussion](https://taylordevices.com/wp-content/uploads/56-Buildings-Design-for-Damping.pdf#page=37) illustrates force, stroke and inspection checks.
3. **Separate mechanisms in comparison runs.** Compare all steel, the same 40 removals without devices if stable, and M6 with verified links under matched gravity, mass, motions and damping assumptions. If a removal case loses stability, report the loss of load path. Compare both orientations over complete records, joint actions at common times, device force and piston travel, residuals and energy. A single Kobe pair or a reduced screen cannot establish general seismic performance.
