# Citation audit tests

Run `python -m pytest -q tests/test_audit_value_citations.py` from the checkout. The [tests](../../../tests/test_audit_value_citations.py) exercise the [static index](../tools/audit_value_citations.py.md) with synthetic locators, JSON pointers and text. A repository check compares the live key count and a real material card link. Broken input files must remain visible. These tests do not establish the applicability of any literature value to a building.
