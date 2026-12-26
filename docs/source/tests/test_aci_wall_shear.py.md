# Tests of the ACI wall shear rule

[Test](../../../tests/test_aci_wall_shear.py) · [Source](../components/nonlinear_time_history/aci_wall_shear.py.md)

The whole check is worked out a second time in lb, in and psi and must give the same ratio as the SI version to 12 digits. The size of one psi must be exact, and the factors 2, 8, 10, 12 and 15 on √f'c in psi must turn into 0.17, 0.66, 0.83, 1.00 and 1.25 in MPa. For M45 the limits must be 3.10 MPa for a storey and 3.88 MPa for a pier. Concrete above 12,000 psi must not count, few bars must lower the limit, and impossible input must stop.

The storey row must use the largest storey force of the history, and every pier its own force and bars. Walls without known bars are left out. A run that has not saved storey forces yet must still give its pier rows.

A plated wall must also be judged by its concrete alone when asked, with a higher use than with its plate.

`test_a_coupling_beam_with_diagonal_bars_may_reach_ten_root_fc` checks 0.85 · 10√f'c for M45 against the same number worked out in psi.
