"""Check source story coverage and full-core desktop routing."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from components.nonlinear_time_history import core_wall_history as core


def test_full_core_keeps_source_supports_and_all_lintel_storeys(monkeypatch):
    diaphragm = [{"storey_number": i} for i in range(1, 26)]
    plan = {str(i*10+j): dict(story=f"Story{i}", bay=f"W{j}")
            for i in range(1, 26) for j in range(4)}
    monkeypatch.setattr(core, "lintel_beam_hinge_plan", lambda *args, **kwargs: plan)
    data = dict(shells=[dict(category="SHEAR WALL", nodes=[8, 9, 102, 103])],
                nodes={"8": [0, 0, 0], "9": [1, 0, 0], "102": [1, 0, 95], "103": [0, 0, 95]},
                base_z_m=0., diaphragms=diaphragm, supports={"8": [1]*6, "9": [1]*6})
    assert core._core_geometry(data)[-1] == [8]
    plan["10"]["story"] = "Story26"
    with pytest.raises(ValueError, match="storeys"):
        core._core_geometry(data)


def test_full_core_uses_shared_wall_dialog(monkeypatch):
    from components.ui import opensees_studio_module as gui
    from components.ui import opensees_studio_native as native
    from components.ui.opensees_studio_runs import _BOUND_RECEIPTS

    case = SimpleNamespace(can_launch_analyses=True)
    launch = Mock()
    monkeypatch.setattr(gui, "_open_wall_diagnostic", launch)
    parent = object()
    gui._launch_analysis(parent, case, core.ACTION)
    launch.assert_called_once_with(parent, case, full_core=True)
    assert native._ANALYSIS_ACTIONS[core.ACTION] == core.LABEL
    assert _BOUND_RECEIPTS[core.STATE] == core.RECEIPT


def test_wall_seam_refinement_shares_existing_junction_and_preserves_source_area():
    coords = {1: (0, 0, 0), 2: (1, 0, 0), 3: (1, 0, 3), 4: (0, 0, 3),
              5: (1, 0, 1), 6: (1, 2, 0), 7: (1, 2, 1), 8: (1, 2, 3)}
    panels = [dict(object="A", nodes=[1, 2, 3, 4], area=3.),
              dict(object="B", nodes=[2, 6, 7, 5], area=2.),
              dict(object="B", nodes=[5, 7, 8, 3], area=4.)]
    source = panels, coords, {}, [1]
    fixed, repairs = core._conform_vertical_seams(source)

    assert repairs == dict(source_unmatched_vertical_seam_nodes=1,
                           added_wall_nodes=1, added_wall_panels=1)
    new_panels, new_coords, _, fixed_supports = fixed
    assert [panel["nodes"] for panel in new_panels[:2]] == [[1, 2, 5, 9], [9, 5, 3, 4]]
    assert [panel["area"] for panel in new_panels[:2]] == [1., 2.]
    assert new_coords[9] == (0, 0, 1)
    assert 9 not in coords and panels[0]["nodes"] == [1, 2, 3, 4]
    assert fixed_supports == [1]
    assert core._conform_vertical_seams(fixed)[0] == fixed
