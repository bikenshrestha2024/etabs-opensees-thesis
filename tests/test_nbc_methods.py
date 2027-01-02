"""Arithmetic and integration of the saved Trial 3 linear calculation tables."""
import pytest

from components.ui import nbc_methods as nbc


def test_missing_layout_or_duplicate_sources_never_fall_back(tmp_path):
    with pytest.raises(ValueError):
        nbc.build("../M0", cases=tmp_path)
    with pytest.raises(FileNotFoundError):
        nbc.build("M2", cases=tmp_path)
    for name in ("one", "two"):
        (tmp_path / name).write_text("{}")
    with pytest.raises(ValueError, match="Multiple"):
        nbc._one(tmp_path, "*")


def test_gravity_script_hash_is_not_model_identity(tmp_path):
    import json

    p = tmp_path / "Gravity_Result_V110.json"
    stamps = {"OpenSees_Complete_Model_Data_V118.json": "model",
              "OpenSees_Complete_Model_Config_V118.json": "config",
              "OpenSees_Complete_Gravity_Model.py": "script"}
    p.write_text(json.dumps(dict(ok=True, model_sha256="script", model_input_sha256=stamps,
                                response_output_errors=[], report={})))
    nbc._gravity_provenance(p, ("model", "config"), "script")
    with pytest.raises(ValueError, match="identity"):
        nbc._gravity_provenance(p, ("model", "other"), "script")


def test_support_resultant_is_not_a_33rd_support(tmp_path):
    p = tmp_path / "ABC.csv"
    data = "combination,support_tag,Fz_kN\n" + "".join(f"ABC,{i},1\n" for i in range(32))
    p.write_text(data + "ABC,GLOBAL_RESULTANT,32\n")
    assert nbc._reactions(p)["Fz_kN"] == "32"
    p.write_text(data + "ABC,GLOBAL_RESULTANT,64\n")
    with pytest.raises(ValueError, match="vertical"):
        nbc._reactions(p)


def test_cqc_preserves_signed_modal_values():
    rho = [[1., .5], [.5, 1.]]
    assert nbc._cqc([4., -3.], rho) == pytest.approx(13 ** .5)
    assert nbc._cqc([4., 3.], rho) == pytest.approx(37 ** .5)
    with pytest.raises(ValueError):
        nbc._cqc([4.], rho)


def test_sls_and_uls_have_different_denominators():
    site = dict(soil="C", Z=.35, I=1., rmu=3.5, omegau=1.4, omegas=1.2)
    assert nbc._spectrum(.05, site, "ULS", "equivalent_static")[-1] == pytest.approx(.875 / 4.9)
    assert nbc._spectrum(.05, site, "SLS", "dynamic")[-1] == pytest.approx(1.75 * .35 * .2 / 1.2)


@pytest.mark.skipif(not (nbc.CASES / "M0").exists(), reason="Requires local saved linear cases")
@pytest.mark.parametrize("layout", [f"M{n}" for n in range(7)])
def test_trial3_linear_case(layout):
    data = nbc.build(layout)
    assert [len(rows) for rows in data.values()] == [4, 54, 4, 100, 384, 12, 300, len(data["Method checks"])]
    assert all(all(list(x) == list(rows[0]) for x in rows) for rows in data.values())
    assert all(abs(r["Balance (kN)"]) < .001 for r in data["Gravity"])
    assert len({r["Case"] for r in data["Load combinations"]}) == 54
    if layout == "M0":
        assert data["Gravity"][0]["Applied (kN)"] == pytest.approx(353123.989172)
        assert data["ESM factors"][0]["W (kN)"] == pytest.approx(317873.896343)
        assert data["MRSM scaling"][0]["Force factor"] == pytest.approx(1.27499784)
    for r in data["ESM factors"]:
        selected = [x for x in data["ESM storeys"] if x["State"] == r["State"] and x["Axis"] == r["Axis"]]
        assert sum(x["Force (kN)"] for x in selected) == pytest.approx(r["Base shear (kN)"])
        assert (r["State"] == "ULS") == (r["Use"] == "Comparison only")
    for r in data["MRSM scaling"]:
        assert r["CQC (kN)"] == pytest.approx(r["Saved CQC (kN)"])
        assert r["Mass (%)"] >= 90
        assert r["Displacement factor"] == 1.
        assert r["Force factor"] >= 1
