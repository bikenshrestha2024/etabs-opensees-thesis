# Ground motions, inherent damping and damper support flexibility

[Contents](README.md) · [Layouts](02_LAYOUTS.md) · [History checks](04_NLTHA_AND_RECORDERS.md) · [Devices](06_DEVICES_AND_BRB.md) · [CHS457 study](../docs/validation/CHS457.md)

**Scope.** These notes interpret three supplied papers for the M0–M6 study. Page numbers refer to printed pages. The numerical examples illustrate methods. They establish neither record acceptance nor device qualification. No new tower histories were run for this review.

## Why can two records with the same spectral acceleration produce different wall forces?

Jack W. Baker (2011), [Conditional Mean Spectrum: Tool for Ground-Motion Selection](https://doi.org/10.1061/%28ASCE%29ST.1943-541X.0000215), *Journal of Structural Engineering* 137(3), 322–331. Supplied as `baker2011.pdf`. See pp. 325–326, Figs. 6–7 and Eqs. (4)–(6), and the limitations on p. 330.

For one magnitude, distance, site and ground-motion model, let $\mu(T)$ and $\sigma(T)$ describe $\ln S_a(T)$. Conditioning at $T_*$ gives

$$
\varepsilon_*=\frac{\ln S_a(T_*)-\mu(T_*)}{\sigma(T_*)},\qquad
E[\ln S_a(T)\mid\varepsilon_*]=\mu(T)+\rho(T,T_*)\sigma(T)\varepsilon_*.
$$

In Baker's example a two-standard-deviation event at 1 s has mean residuals of 1.50 at 2 s and 0.88 at 0.2 s. The correlations are 0.75 and 0.44 respectively. A high first-mode ordinate therefore leaves substantial uncertainty in the higher-mode excitation. Exponentiating the conditional log mean gives the median under the lognormal assumption. A suite matching that curve still needs a check of dispersion, duration and pulse characteristics.

**Application.** Use this as a separate hazard sensitivity when site deaggregation and a suitable correlation model are available. Retain the [NBC selection and scaling checks](04_NLTHA_AND_RECORDERS.md#ground-motion-checks-in-the-order-i-would-present-them) for the code comparison. Recalculate the modal period range for each changed mass and stiffness model. Document whether one common set of pairs and factors satisfies every layout. If scaling differs, disclose the difference before attributing a response change to the dampers. Preserve the paired waveforms, signs and common time axis. XY and YX give two orientations of one event.

## Could the numerical damping hide yielding?

John F. Hall (2006), [Problems encountered from the use (or misuse) of Rayleigh damping](https://doi.org/10.1002/eqe.541), *Earthquake Engineering & Structural Dynamics* 35, 525–545. Supplied as `hall2006.pdf`. See p. 527, Eqs. (2) and (4), p. 535, Fig. 7 and Eq. (13), and pp. 544–545.

For proportional damping in a linear model,

$$
C=a_M M+a_K K,\qquad \xi_i=\frac{a_M}{2\omega_i}+\frac{a_K\omega_i}{2}.
$$

Two fitted frequencies leave all other ratios determined by this curve. The mass term grows at low frequency and the stiffness term at high frequency. After local softening, a damping force based on the initial stiffness can become large relative to the restoring force. Hall also warns about abrupt changes when using tangent stiffness. His isolation example illustrates the mass term's sensitivity to long periods. This building has a different support system.

**Application.** Check `Initial_Modal_Damping.json`, `Rayleigh_Damping_Assignment.json` and `OpenSees_Bidirectional_Input_Commands.json` for the actual case. The [history driver](../components/nonlinear_time_history/building_exploratory.py) supports multiple assignment modes. Its [structural region routine](../components/nonlinear_time_history/damping_regions.py) excludes device links and trusses from the stiffness term. The fourth [OpenSees Rayleigh coefficient](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/damping/rayleigh.html) multiplies the last committed stiffness. A reported initial modal ratio alone cannot validate damping after yielding or under partial region assignment.

Compare identical input pairs and gravity states while varying only the inherent damping assumption. Track structural viscous work, material hysteresis, device work and the energy residual separately. Compare local damping forces with simultaneous restoring forces near yielding and reversals. A converged solution can still dissipate too much energy.

## How stiff does the damper support need to be?

Julián M. Londoño, David J. Wagg and Simon A. Neild (2014), [Supporting brace sizing in structures with added linear viscous fluid dampers: A filter design solution](https://doi.org/10.1002/eqe.2433), *Earthquake Engineering & Structural Dynamics* 43, 1999–2013. See p. 2001, Fig. 1 and Eq. (1b), pp. 2002–2003, Figs. 2–3 and Eqs. (5)–(8), p. 2008, Table I, and p. 2011, Figs. 10–11 and Tables IV–V.

For a **linear** dashpot $c$ and series spring $K$, the total axial motion $x$ includes spring extension $F/K$. For harmonic motion at angular frequency $\omega=2\pi f$, the ratio of force amplitude to that of the same dashpot on rigid support is

$$
F+\frac cK\dot F=c\dot x,\qquad
\eta=\frac{1}{\sqrt{1+(\omega c/K)^2}},\qquad
K_{\min}=\frac{\omega_t c}{\sqrt{\eta_t^{-2}-1}}.
$$

At 98% target amplitude this gives $K_{\min}\approx4.925\,\omega_t c$. This is an illustrative amplitude target. Energy and peak drift have different measures. The paper's single-degree example gives 253.3 kN/m against 1,500 kN/m for a ten-times-storey-stiffness rule. In its ten-degree example, raising the target from the first frequency to 3.5 Hz reduced the normalized peak damper force from 6.43 to 5.86 under Northridge and increased it from 9.37 to 9.99 under Imperial Valley. Response depends on the excitation.

**Why can't we substitute 5,200 for $c$?** The [project device](06_DEVICES_AND_BRB.md) uses $F=C_d|v_d|^{0.4}\operatorname{sgn}(v_d)$ with $C_d=5200$ kN·(s/m)⁰·⁴ and dashpot speed $v_d$. At nonzero speed, the secant coefficient is $C_d|v_d|^{-0.6}$ and the tangent coefficient is 0.4 times that. Increasing speed tenfold divides the secant coefficient by about four. A constant linear coefficient has different units and cannot capture this variation.

For elastic components carrying the same axial force, sum the compliances $1/K_{\rm eff}=1/K_{\rm brace}+1/K_{\rm device}+1/K_{\rm connections}$. Include each flexibility once. Check what the [OpenSees ViscousDamper](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) spring already includes. The steel belt and the building frame affect the pin motions. Their stiffness cannot automatically be placed in this scalar series sum.

## What evidence should I show for an apex connection?

1. Identify the device leg, both pins, local positive axis, record, direction, model version and committed time. M2, M4 and M6 have 20, 20 and 40 proposed damped legs respectively. Compare their matching steel layouts M1, M3 and M5 and the M0 baseline.
2. For the gap-free Maxwell component, use simultaneous signed samples $x_d(t)=x(t)-F(t)/K$. At the reference $K=362478.461$ kN/m, an illustrative 3,000 kN gives 8.28 mm of elastic extension. Subtract this from the extension at that instant. Check peak piston travel separately. Dashpot work is $\int F\,dx-\Delta(F^2/2K)$ with energy-conjugate signs.
3. Resolve both leg end forces into the same axes and add them at each time step. Retain concurrent beam and column axial force, two shears, torsion and both moments, including the gravity state exactly once. Repeat at the governing interaction instant. Component maxima from unrelated times or unsigned response-spectrum envelopes cannot reconstruct that signed vector.
4. Verify full-record completion, connection flexibility, force, stroke, velocity, cumulative energy and temperature against device and test data. The CHS trial's linear forces cannot establish nonlinear FVD performance.

## How were the short intervals of the earthquakes chosen?

A full nonlinear record takes hours. Quick checks therefore run only the seconds in which the members of M0 to M6 are loaded most. The [peak time study](../REPORTS/STUDIES/Peak_Times_8_Earthquakes/Peak_Times_and_Intervals.docx) followed every member through all eight pairs in XY and YX and compared its histories with 17 finished nonlinear runs. Explain why the largest beam moment, wall shear and damper stroke come at different seconds, and why the largest ground acceleration is a poor guide for a tall building.

**Expected follow-up.** Is a short interval enough for acceptance? No. NBC 105:2025 main code §9.3, printed pp. 45–48, asks for full records. The interval begins from rest, so earlier damage and the residual drift are missing. [Method and sources](../docs/source/components/nonlinear_time_history/member_windows.py.md).
