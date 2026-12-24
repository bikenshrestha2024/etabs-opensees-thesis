# Tests of the Studio earthquake cases and dampers

The linked companion exposes the shear summary only when the paired table exists.

The linked companion test checks that the matched shear comparison link appears only with a saved table, correct case path and current model and configuration hashes.

[Source](../../../tests/test_opensees_studio_cases.py) · [Module guide](../components/ui/opensees_studio_cases.py.md)

The tests check that:

- static rows keep their sign and spectrum rows do not repeat it;
- rows that cannot be written are listed;
- every combination and history case refers to an existing case or pattern;
- a saved basis of another model is not used;
- fixed supports carry no horizontal mass;
- sized legs replace their host braces;
- a layout without dampers receives the reference size only;
- both model trees show the new entries.

## Recorder audit and stiffness review

The linked comparison test covers both Office files and method-specific shear with stale configuration and cross-layout rejection.

It also checks that published references and solver files are accessible in both companions, while a missing citation file has no link.
