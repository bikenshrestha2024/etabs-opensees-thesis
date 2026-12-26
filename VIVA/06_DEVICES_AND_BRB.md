# From a moving pin to a device specification

[Contents](README.md) · [Device locations](02_LAYOUTS.md) · [Primary sources](08_REFERENCES.md)

## Draw the load path

Core rotation moves one end of an outrigger. Perimeter column axial shortening and beam flexure move the opposite connection. The relative motion projected on the diagonal drives the leg. The leg force returns through both pins to the apex beam, column and core. A belt can distribute this force across several columns. The two apex forces need vector addition at the **same instant**.

For small displacements let $\mathbf n$ point along the initial leg from pin $i$ to $j$. Then $u=(\mathbf u_j-\mathbf u_i)\cdot\mathbf n$. For a large rotation, check the change in actual chord length and use the element’s own kinematics. Do not drive the damper with roof drift or divide total base shear by the number of legs.

## The selected fluid viscous damper

The R90 trial uses one nonlinear Maxwell device per damped leg. The [OpenSees ViscousDamper material](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) puts the axial spring and dashpot in series. For an ideal device without a gap, take positive extension and its conjugate internal force.

$$
u=u_s+u_d,\qquad u_s=F/K,\qquad F=C_d|\dot u_d|^\alpha \operatorname{sgn}(\dot u_d)
$$

| Per leg | Value | What to defend |
|---|---:|---|
| $C_d$ | 5,200 kN·(s/m)⁰·⁴ | The numerical value changes with units and exponent |
| $\alpha$ | 0.4 | Doubling dashpot speed multiplies force by $2^{0.4}=1.320$ |
| $K$ | 362,478.461 kN/m | Confirm which support and device flexibilities this includes |

**Board example.** At a dashpot speed of 0.10 m/s, $F=5200(0.10)^{0.4}=2070.16$ kN. The spring extension is 5.71 mm and the instantaneous dissipation is $F\dot u_d=207.02$ kW. A pin-to-pin velocity of 0.10 m/s would require the spring velocity to be subtracted first. Using mm/s directly with this coefficient would inflate force by $1000^{0.4}\approx15.85$.

For samples of total extension and internal force, sum trapezoids $\sum (F_i+F_{i+1})(u_{i+1}-u_i)/2$. Subtract the change in spring energy $\Delta(F^2/2K)$ to estimate dashpot work. Units are kN·m or kJ. Check the recorder sign convention, sample rate and initial force first. Positive net dashpot work is an energy check. A peak force times a peak extension is a poor estimate of cyclic work.

## Read the archived sizing table carefully

[Reduced sizing study, 25 December 2026](../REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/Envelope.csv)

| Configuration | Devices | Per-leg design force (kN) | Reported travel (mm) |
|---|---:|---:|---:|
| M2 | 20 | 2,828.95 | 48.96 |
| M4 | 20 | 2,716.42 | 42.74 |
| M6 | 40 | 2,695.99 | 41.91 |

In M2 the speed case is Kocaeli YX ×0.85 on leg 710006. The travel case is Gorkha XY ×0.85 on leg 710014. Pairing the two maxima would invent a time step. These figures describe a prior reduced study. The new plate mass and explicit coupling-beam stiffness require fresh device verification in the full nonlinear model.

For procurement, obtain extension and compression limits from the installed neutral position, velocity, dissipated energy per event, thermal cycling, temperature and property bounds, relief behaviour, pin loads, end connections and qualification data. Include installation tolerances and gravity movement. State whether a supplier quotes ± displacement or total stroke. Hold any final selection open until all governing cases and available hardware agree.

## Future comparison with buckling-restrained braces

A BRB dissipates energy through axial yielding of a steel core. The restraining system controls buckling while allowing the intended axial strain. The core, transitions and connections contribute elastic compliance. An idealized estimate is

$$
P_y=A_c f_y,\qquad K_\mathrm{eff}^{-1}=\sum_i L_i/(E_i A_i) + C_\mathrm{connections}.
$$

For a hypothetical 4,000 mm² yielding core at 250 MPa, $P_y=1000$ kN. With a 3,000 mm yield length and $E=200000$ MPa the yielding part alone has stiffness 266.7 kN/mm and first-yield extension 3.75 mm. Extra compliance increases total yield displacement. Actual tension hardening and compression amplification require representative tests. Use the qualified expected strength, hardening factor $\omega$ and compression adjustment $\beta$ consistently in adjoining-member demands. See [NIST GCR 15-917-34](08_REFERENCES.md).

1. Copy M2, M4 and M6 under new BRB study names. Replace each FVD once at its own pins. Confirm 20, 20 and 40 active BRB legs with no parallel FVD or old radial host.
2. Preserve belts, cap geometry, common sections, soil and input pairs. Recompute actual mass, periods and gravity loads for each build. Add a second equal-mass sensitivity if the research question requires isolating stiffness.
3. Calibrate force–deformation loops, tension/compression asymmetry, strain hardening, cumulative plastic strain and fatigue against cyclic qualification data. Validate on a different loading protocol. A generic steel material alone cannot establish device performance.
4. Compare paired records at common intensity, then separately repeat the required design scaling. Report peak and residual drift, floor acceleration, core and foundation actions, brace ductility, connection demands and replacement needs. Compare loop areas per device and building totals.
5. Explain the trade. A BRB adds substantial initial stiffness and can accumulate permanent strain. A viscous device is sensitive to rate, stroke and heating. Neither option guarantees recentering of a damaged RC frame. The choice depends on the stated objectives and feasibility constraints.
