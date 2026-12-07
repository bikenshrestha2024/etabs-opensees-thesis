# niroomandi2016_wall_fe.py

**Python source:** [components/sections/niroomandi2016_wall_fe.py](../../../../components/sections/niroomandi2016_wall_fe.py)
**Tests:** [tests/test_l072_niroomandi_2016_nzsee_20261205.py](../../../../tests/test_l072_niroomandi_2016_nzsee_20261205.py)

[REF L072] Niroomandi, Pampanin, Dhakal and Soleymani Ashtiani, *Finite element analysis of RC rectangular shear walls under bi-directional loading*, 2016 NZSEE Conference (paper O-48, no DOI). Read in full 2026-12-05 (all 12 pages; pp. 3 and 5 viewed as images). Two uploads compared (O-48 draft of 2016-03-25 and NZSEE16 final of 2016-04-03): same equations, tables and numbers. Ledger: `engineering/agent_edits/20261205_L072_niroomandi_2016_nzsee.md`.

## Contents
- `elastic_modulus` (eq. 1, 5000 sqrt(f'c)), `volumetric_ratio` (rho_s = Avx/(dc s) + Avy/(bc s)), `ultimate_strain` (eq. 2 with eps_su = 0.06, times 1.5 when `flexure=True`, the paper's choice), `fracture_energy` (eq. 3, Remmel; unit not printed).
- Register keys `niroomandi2016.*`: Tables 1-3 (Kabeyasawa et al. 2014 walls WC and WD), loading drifts, Sec. 3.1 results, discrepancies.
- `ultimate_strain` passes the registered L072 intercept and coefficient to the shared equation before applying the optional flexure factor.

## Applicability and consumers
The model is a DIANA curved-shell (Q20SH) total-strain rotating-crack model of one-third-scale Japanese walls; it is not the thesis OpenSees wall model. `column_confinement_option.ASSUMPTIONS['hoop_ultimate_strain'] = 0.06` cites this paper; the register checks it (MATCH). The Ec 5000 row is a register cross-check against `mander1988.Ec_coeff` only (no code reads either key; production `concrete_grade` uses the IS 456 5000 sqrt(fck) on cube strength). The 1.5 factor on eq. 2 is not used by the repository (eps_cu in the column core option is eq. 2 without the factor, k = 0.6 default or 1.4).

## Documented discrepancies
1. The 1.5 factor is said to apply to 'Eq. (1)', which is Ec; the strain is Eq. (2).
2. Two captions read 'Figure 9' (WD-1D model and bi-directional deformation); no Figure 7 caption.
3. Table 1 row 'Wall height / In-plane shear span ratio, M/V (mm)' carries a length (1925 mm).
4. The Kabeyasawa sentence (Sec. 1) is garbled about direction; read as uni/bi deformation ratio 1.2-1.33.
5. Draft O-48 against final NZSEE16: Elwood et al. 2011/2014 against 2012, Mander 1988b against 1988; no value differs.
