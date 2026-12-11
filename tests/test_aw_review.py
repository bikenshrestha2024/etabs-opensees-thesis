import json
import pytest
from components.equivalent_static import aw_review as ar

AWX, AWY, H = 2.07317452, 2.20308033, 95.0


def _rev(**kw):
    r = dict(decision=ar.DECISION, reviewer="Bikesh Shrestha", date="2026-12-10",
             source_note="2x12 m X walls, NBC 105 empirical period", aw_x_m2=AWX, aw_y_m2=AWY, height_m=H)
    r.update(kw)
    return r


def test_valid():
    assert ar.validate_review(_rev(), AWX, AWY, H)


@pytest.mark.parametrize("kw", [dict(reviewer="Claude"), dict(reviewer=""), dict(date="10/12/2026"),
                                dict(source_note="ok"), dict(decision="DRAFT"), dict(aw_x_m2=2.0), dict(height_m=90.0)])
def test_rejects(kw):
    with pytest.raises(ValueError):
        ar.validate_review(_rev(**kw), AWX, AWY, H)


def test_evaluate_paths(tmp_path):
    assert ar.evaluate(AWX, AWY, H, tmp_path, env={})[0] is False
    ar.write_review(tmp_path / ar.REVIEW_FILE, "Bikesh Shrestha", "2x12 m X walls reviewed", AWX, AWY, H)
    ok, rec = ar.evaluate(AWX, AWY, H, tmp_path, env={})
    assert ok and rec["reviewer"] == "Bikesh Shrestha"
    ok, rec = ar.evaluate(AWX * 1.1, AWY, H, tmp_path, env={})
    assert not ok and rec["status"] == "REVIEW_REJECTED"


def test_write_never_overwrites(tmp_path):
    f = tmp_path / "r.json"
    ar.write_review(f, "Bikesh Shrestha", "2x12 m X walls reviewed", AWX, AWY, H)
    with pytest.raises(FileExistsError):
        ar.write_review(f, "Bikesh Shrestha", "2x12 m X walls reviewed", AWX, AWY, H)
    assert json.loads(f.read_text())["decision"] == ar.DECISION
