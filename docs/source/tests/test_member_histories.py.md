# Member history and state tests

[Test](../../../tests/test_member_histories.py) · [Histories](../components/nonlinear_time_history/member_histories.py.md) · [States](../components/nonlinear_time_history/member_states.py.md)

A fibre column, a fibre beam and one wall element are pushed in OpenSeesPy. Saved histories must equal what the elements reported, and a half-written row is left out. The inventory must refuse an elastic column, an unconfined core and a pier without confined ends. The state must follow the strain of the corner bars, before and after yield.
