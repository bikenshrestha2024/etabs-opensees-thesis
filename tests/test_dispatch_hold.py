"""[REF tools/preview50_sizing/README.md]"""

from types import SimpleNamespace
import pytest
from components.ui import studio_damped_nltha as studio
from tools.preview50_sizing.assigned import frame_map


def test_hold_collects_finished_children_and_refuses_starts(tmp_path):
    job = {"root": tmp_path / "M0"}
    flag = tmp_path / studio.QUEUE_FOLDER / studio.START_HOLD
    flag.parent.mkdir()
    flag.touch()
    q = studio.Queue(popen=lambda *a, **kw: pytest.fail("worker started"))
    q.add([job], 7)
    live = {"process": SimpleNamespace(poll=lambda: None)}
    done = {"process": SimpleNamespace(poll=lambda: 0)}
    q.active = [live, done]
    q.pump()
    assert q.active == [live] and q.finished == [done] and q.waiting == [job]
    assert not q.on_hold and studio.starts_paused(tmp_path)
    assert not studio.starts_paused(tmp_path / "other")
    with pytest.raises(ValueError, match="New runs paused"):
        studio.start_queue([job], 7)
    with pytest.raises(ValueError, match="New runs paused"):
        studio.run_queue([job], 7)


def test_assignments_are_complete_exact_and_unique():
    f = dict(category="BEAM", object="269", physical_width_m=0.9, physical_depth_m=1.15)
    b = dict(
        beam="269",
        width_mm=900,
        depth_mm=1150,
        longitudinal_fy_MPa=550,
        fck_MPa=45,
        segments=[0],
    )
    cage = dict(beams=[b], columns=[])
    assert frame_map([f], cage)[0] is b
    for change in [
        dict(beam="341"),
        dict(depth_mm=1250),
        dict(segments=[0, 0]),
        dict(segments=[]),
        dict(segments=[-1]),
        dict(longitudinal_fy_MPa=500),
    ]:
        with pytest.raises(ValueError):
            frame_map([f], dict(beams=[dict(b, **change)], columns=[]))
