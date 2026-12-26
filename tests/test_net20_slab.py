"""Shared-node transfer checks. [REF docs/source/tests/test_net20_slab.py.md]"""

import numpy as np
import pytest

from components.nbc105 import net20_slab as slab


def test_signed_shell_forces_use_variable_offsets():
    data = dict(tags=np.array([9, 3, 6]), sizes=np.array([12, 24, 24]),
                global_end_forces=np.zeros(60))
    data["global_end_forces"][14::6] = [4, -1, -1, -2, 5, -1, -2, -2]
    cells = {6: [4, 5, 6, 1], 3: [1, 2, 3, 4]}
    assert slab._resultants(data, cells) == {1: 2, 2: -1, 3: -1, 4: 3, 5: -1, 6: -2}
    data["global_end_forces"][14] += 1
    with pytest.raises(ValueError, match="self-equilibrium"):
        slab._resultants(data, cells)
    with pytest.raises(ValueError, match="floor shell record"):
        slab._resultants(data, {9: [1, 2, 3, 4]})


def test_vertical_support_precedence_and_transfer_arms():
    groups = slab._groups({1, 2, 3, 4, 5}, {1, 6}, {2, 3}, {1, 2, 4})
    assert groups == {"column": {1}, "wall_or_arm": {2, 3},
                      "beam_line": {4}, "interior": {5}}
    with pytest.raises(ValueError, match="ambiguous"):
        slab._groups({1}, {1}, {1}, set())


def test_net20_only(tmp_path):
    with pytest.raises(ValueError, match="NET20 only"):
        slab.build(tmp_path / "CHS406_NET45")
