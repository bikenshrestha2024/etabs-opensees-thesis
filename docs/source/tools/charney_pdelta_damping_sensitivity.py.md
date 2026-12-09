# Charney P-Delta Rayleigh damping sensitivity (diagnostic)

**Source:** `tools/charney_pdelta_damping_sensitivity.py`. Reference: L045 Charney (2008), Eqs. 6, 7 and 11, through `components/sections/rayleigh_damping_charney2008.py`.

Order-of-magnitude check of how much geometric (P-Delta) stiffness changes Rayleigh damping ratios when the NLTHA runner uses `C = alphaM*M + betaK*K_committed`. It uses a shear-building idealisation, no solver, no ETABS, and changes nothing in the thesis model.

## Input
CSV, top storey first: `storey,height_m,weight_kN,stiffness_kN_per_m`. Use the gravity weight that acts as the P-Delta axial load (the full 1.0D+1.0L case is the repo's gravity benchmark; Table 5-1 seismic weight is a different case and drives the mass only if you choose it). Mass is W/g with g = 9.81.

## Run (Windows or Linux)
```powershell
python tools/charney_pdelta_damping_sensitivity.py storeys.csv --modes 1 9 --zeta 0.05
python tools/charney_pdelta_damping_sensitivity.py storeys.csv --out "D:\scratch\charney_check"
```

## Method
K0 from storey springs, Kg from negative springs P_i/h_i (P_i = weight of storey i and everything above), K_t = K0 + Kg. Coefficients are fitted on the K0 frequencies of two chosen modes. Report per mode: damping when the matrix uses K_t (committed) and when it uses K0 (Eq. 11 measured in the K_t modes). A K_t that is not positive definite is rejected.

## Limits
Geometric stiffness only; no yielding or stiffness loss; uniform-storey idealisation of an outrigger building; replace the storey stiffness with values from the ETABS or OpenSees model before reading anything into it. Not an acceptance check. Native: not run.
