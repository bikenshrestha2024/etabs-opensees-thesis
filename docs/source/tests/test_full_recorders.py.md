# Full recorder tests

[Test](../../../tests/test_full_recorders.py) · [Module](../components/nonlinear_time_history/full_recorders.py.md)

A two-storey elastic frame in OpenSeesPy carries known vertical and horizontal loads. The tests compare storey shear, axial force, overturning moment and support reactions with hand statics, and read back the native envelope of every column. A pulled slab strip must return its force per metre and the storey below its floor. An incomplete envelope file must be refused. Peaks saved in parts must equal those of one recorder over the whole run, and a stopped run must leave readable files. A file held open by another program must not stop the run.

## Recorder audit and stiffness review

The panel test exercises the interior response, horizontal steel and explicit logging of rejected force channels.
