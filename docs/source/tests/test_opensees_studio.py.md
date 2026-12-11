# OpenSees Studio launcher regression tests

The tests cover Windows executable discovery, explicit executable selection and
setup errors using temporary paths. A synthetic Python child verifies source
startup, argument quoting, absolute `.ospj` paths, environment isolation and exit
status propagation. Invalid project paths are rejected before a child starts.

```sh
python -m pytest -q tests/test_opensees_studio.py
```

[Test source](../../../tests/test_opensees_studio.py) · [Launcher source guide](../components/ui/opensees_studio.py.md)
