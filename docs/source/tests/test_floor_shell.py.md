# Test of the floor element

[Test](../../../tests/test_floor_shell.py) · [Reason](../components/shared/shell_actions.py.md#floor-element)

- A beam with a slab on both sides keeps its load on the 1.5 m mesh of the model. The answer is compared with a mesh eight times finer.
- The beam moment is the same on both sides of a node.
- The element used before 26 December 2026 fails both checks, for a cracked and for a yielded beam.
- The model builder uses this element for every floor.
