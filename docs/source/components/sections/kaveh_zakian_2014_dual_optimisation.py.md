# kaveh_zakian_2014_dual_optimisation.py

**Python source:** [components/sections/kaveh_zakian_2014_dual_optimisation.py](../../../../components/sections/kaveh_zakian_2014_dual_optimisation.py)
**Tests:** [tests/test_l052_kaveh_zakian_2014_20261205.py](../../../../tests/test_l052_kaveh_zakian_2014_20261205.py)

[REF L052] Kaveh and Zakian, *Optimal Seismic Design of Reinforced Concrete Shear Wall-Frame Structures*, KSCE J. Civ. Eng. 18(7) 2181-2190 (2014), doi:10.1007/s12205-014-0640-x (Crossref checked: title, Kaveh/Zakian, 18(7), 2181-2190). Read in full 2026-12-05 (all 10 pages; pp. 2184-2190 viewed as images). The earlier upload `0001.KSCE12-640re.pdf` is the online-first version of the same paper (same numbers). Ledger: `engineering/agent_edits/20261205_L052_kaveh_zakian_2014.md`.

## Contents
- `penalty_factor` (eq. 7), `column_strength_constraint` (eqs. 8-9, capacity point supplied), `flange_demands` (eq. 16), `flange_tension_capacity` / `flange_compression_capacity` (eq. 17; the same forms give Table 1 phiP0' and phiP0 exactly), `strong_column_constraint` (eq. 20), `positive_moment_constraint` (eq. 13), `wall_web_length` (lw = hw + 2 tf), `shear_wall_cost` (eq. 3).
- Register keys `kaveh2014.*`: database ranges and counts, unit costs, factors, design-example inputs, Table 4 optimum, eight printed Table 1 rows (`KAVEH2014_TABLE1`), Fig. 11 peak drift (DIGITIZED), discrepancies.

Supply the capacity point on the same ray as the demand. For the penalty, pass column strength margins in the first argument and strong-column and positive-moment margins in `minimum_constraints`. The latter uses the paper's `g >= 0` convention. The penalty sums the magnitudes of violated margins from both arguments.

## Applicability
CONTEXT ONLY. A cost-optimisation study of a 20-storey ACI 318-11 / ASCE 7-10 dual system with equivalent static linear analysis; it gives no nonlinear material, element or damping value and no NBC 105:2025 provision. Useful for the thesis only as background on the dual-system frame share (25 percent of lateral load on the frame alone, FEMA-451) and the strong-column check. The CSS algorithm is not implemented.

## Documented discrepancies
1. Sec. 5 prints the steel strength as 'fc = 392 MPa'; Table 1 reproduces only with fy = 392 MPa.
2. Steel density printed '7850$/m3' (unit kg/m3).
3. Eq. 8 prints OA from phi Pu, phi Mu (demand symbols); read literally g1 = 1/phi - 1 always. The function takes A as input.
4. Eq. 4 sums the beam formwork over ncg and nc(i) (column-group indices).
5. Sec. 4.3.1 cites the flowchart as Fig. 6 (it is Fig. 5).
6. Table 3 heads both bar-count columns N_rl (second is N_ud).
7. alpha described as '0.3 times of the considered beam span length' while eq. 2 multiplies alpha by L (alpha = 0.3).
Not printed: the 0.80 factor of phiP0(max) (derived from Table 1, registered DERIVED_FROM_PUBLISHED; used only by the tests, no module reads it), the storey height and bay widths of Fig. 6.
