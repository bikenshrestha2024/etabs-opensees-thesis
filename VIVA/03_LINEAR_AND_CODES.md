# Gravity, stability and spectra

[Contents](README.md) · [Nonlinear analysis](04_NLTHA_AND_RECORDERS.md) · [Code and literature register](08_REFERENCES.md)

## Start a calculation by naming its purpose

| Purpose | Loads and check |
|---|---|
| Full gravity benchmark | 1.0D + 1.0L. Sum applied forces and signed fixed-support reactions. Compare independent source loads, moments and point reactions. |
| Seismic weight | NBC §5.2, Table 5-1. Include permanent weight once, storage live at 0.60, ordinary live at 0.30 and applicable roof live at zero. Allocate between adjacent mid-storey heights. Divide weight by g for mass. |
| Initial geometric sensitivity | IS 16700 §7.2(d), adopted for this project. Use 1.2D + 0.5L ± 1.5E for earthquake. For X and Y, take both E signs and both eccentricity signs, giving eight initial cases. |
| Parallel-system limit-state effects | NBC §3.6.1. Include 1.2D + 1.5L, D + λL ± E and 0.9D ± E. Also consider 1.2D + 0.5L + S where the additional loads apply. Preserve the signs of simultaneous actions. |
| Dynamic gravity state | NBC §§8.1.1.2–3 and 9.3.1.2–3. Establish the §5.2 gravity load and include P–Delta. Demonstrate the state transition. Avoid applying a held static earthquake and the same dynamic action twice. |

For the specified building the top occupied level has ordinary live load. At 1,920 kN assigned live load this adds 576 kN to seismic weight and 1,920 kN to the benchmark. A different occupancy changes the calculation. The owner previously confirmed no snow, static liquid or earth-pressure actions and no §4.3 triggers. Revisit these assumptions if the design changes. Nonparallel lateral systems require the orthogonal combination rules of §3.6.2. Do not append a 30% secondary component to every case by habit.

**A useful diagnostic.** A globally balanced reaction sum can coexist with the wrong local transfer through a wall corner. Compare coordinates, offsets, diaphragm constraints, stiffness, support definitions and each load pattern before interpreting mismatches.

## Stiffness and system selection

These elastic flexural factors multiply $E_c I_g$. See NBC §3.4 and Table 3-1 or the named supplementary basis.

| Member | ULS | SLS | Qualification |
|---|---:|---:|---|
| Typical RC beam | 0.35 | 0.70 | Check compatibility torsion separately |
| RC column | 0.70 | 0.90 | Verify axial demand and deformation capacity |
| Cracked wall | 0.50 | 0.70 | Document the cracked state |
| Uncracked wall | 0.80 | 0.90 | Do not interchange with the cracked case |
| Flat slab | 0.25 | 0.50 | NBC flat-slab row |
| Conventional slab in this project | 0.25 | 0.35 | Supplementary IS 16700 Table 5 |

NBC's 10% cracked RC beam torsional recommendation applies to **compatibility torsion**. Equilibrium torsion provides a required force path. Demonstrate that path before reducing torsion. The special [coupling beam](05_MEMBERS_AND_DETAILS.md) has an explicit rational stiffness assumption. An elastic modifier applied again to a nonlinear fibre section may double-count cracking.

The reference script uses soil C, Z = 0.35, I = 1.0, $R_\mu = 3.5$, $\Omega_u=1.4$ and $\Omega_s=1.2$. Verify site and geotechnical evidence independently. NBC Table 5-2 rows 19 and 20 give this same set for the two dual wall systems. Adding a plate alone cannot qualify a composite system. The definition on printed p. 3 requires the moment frame to independently resist at least 25% of design base shear. Test the gravity-supported frame with an appropriate load distribution, second-order effects and member checks. A 25% reaction share in the intact building does not demonstrate independence.

## Reproduce the equivalent static method

For this 95 m building, with periods above 0.5 s, §3.2.1 leaves ULS ESM as a comparison and the minimum base-shear reference for MRSM. ESM is available for SLS.

1. Use the floor weights $W_i$ and a trial lateral distribution $F_i$. Calculate floor centre-of-mass displacements $d_i$. Under §5.1 use
   $$T_R=2\pi\sqrt{\frac{\sum W_i d_i^2}{g\sum F_i d_i}},\qquad T_d=\min(T_R,1.25T_{emp}).$$
2. For the wall-based empirical expression used here, $T_{emp}=0.075 H^{0.75}/\sqrt{A_w}$. The model-aligned reference grouped two 12 m X lines and three 6 m Y lines, giving X = 2.0731745 m² and Y = 2.2030803 m². The opening deduction and length used to characterise a continuous wall require justification. The first-storey effective area used for period estimation and the local shear area have different purposes. Document how a plated model treats each.
3. NBC §§4 and 6 give $C(T)=Z I C_h(T)$, $C_d=C/(R_\mu\Omega_u)$ at ULS and $C_d=0.20C/\Omega_s$ at SLS. Use the proper spectral shape for each method. Compute $V=C_d W$. Distribute
   $$F_i=V\,\frac{W_i h_i^k}{\sum_j W_j h_j^k}.$$
   The exponent is 1 up to 0.5 s and 2 from 2.5 s. Interpolate between them. Check that all floor forces sum to V.
4. For accidental torsion, apply both signs of eccentricity $0.05b$ using the transverse plan dimension under §5.6. Compare edge and centre drifts. The most critical edge can change from floor to floor.

## Modal response spectrum method

The eigenproblem is $K\phi_j=\omega_j^2 M\phi_j$. For an influence vector $r$, the effective modal mass is

$$m_j^*=\frac{(\phi_j^T M r)^2}{\phi_j^T M\phi_j}.$$

Check participation separately in X and Y. NBC §§7.3–7.4 require at least 90% in the direction studied. The text on p. 41 also addresses the 33 Hz boundary and a missing-mass correction for higher frequencies. Document the frequency range and treatment of excluded content. Ninety percent alone does not demonstrate that this check was performed. Check closely spaced modes within 15% and the combination method. CQC uses cross-modal correlation. Apply it to each response quantity, including modal interstorey differences, before enveloping.

**Live calculation using the original M0 ULS X positive eccentricity row.** In the [reference CSV](../REPORTS/STUDIES/R90/Standalone/Explicit/Response.csv), the base shears are 24,493.47 kN static and 18,749.69 kN raw dynamic. Hence §7.5 gives

$$s=\max(1,V_{ESM}/V_{MRSM})=1.30634.$$

Scale member forces, storey shear and base reactions. Preserve the displacement and drift response without this multiplier. The separate first-order member domain gives 18,902.28 kN and a factor of 1.29579. Use the factor belonging to each domain. The unscaled MRSM drift in this row is 0.60128% at **ULS**. Comparing it to 0.60% would apply the SLS limit to the wrong result.

## A defensible drift and stability answer

For 3.8 m height, 2.5% ULS is 95 mm and 0.60% SLS is 22.8 mm of relative floor displacement under §5.5.3. Use simultaneous displacements at a common plan location. Confirm all required displacement factors and directional combinations. For illustration, 17 mm divided by 3,800 mm gives 0.447%.

A secondary moment arises from gravity acting through lateral displacement. The diagnostic $\theta=P\Delta/(Vh)$ compares this to the storey overturning scale. It does not replace a second-order analysis. A soft storey under §5.4.1.2 concerns stiffness below 70% of the storey above or 80% of the average of the three above. A weak storey under §5.4.1.1 concerns **strength** below 80% of the one above. Stiffening the outrigger level can depress the adjacent ratio at the floor below.
