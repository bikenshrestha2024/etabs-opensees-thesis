# Designed Core Switches

Run [the targeted tests](../../../tests/test_designed_core_switches.py) with `python -m pytest -q tests/test_designed_core_switches.py`. Check that the designed frame maps the two core options independently. Verify the concrete commands, reported properties and caching on a recording stub. Conflicting material choices must raise an error. This test does not calibrate confinement.

## Review 57

Checks mixed tie dimensions and area, peak-before-cutoff order and valid stiffness before the material reaches the OpenSees interface. The checks use a command trace.
