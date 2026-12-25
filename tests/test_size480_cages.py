"""Independent limits and cage geometry tests for Size480."""
import numpy as np
import pytest
from components.nbc105 import size480_cages as c


def test_half_limit_any_tension():
    assert c.limit(-.1) == 2
    assert c.limit(0) == 4
    assert c.limit(None) == 2


def test_development_and_lap():
    assert c.ld(36) == 1296
    assert c.ld(25, diagonal=True) == 1350
    assert c.splice(2800, 1028, 32, 16, 100, True)["window_mm"] == 0
    assert c.splice(4900, 921.5, 25, 16, 100, False)["one_group"]
    assert not c.splice(4900, 921.5, 25, 16, 100, False)["two_groups"]


def test_bend():
    p = c.hook(525, 53.5, False)
    assert np.allclose(p[-1], [525, 53.5+112.5+300])
    assert np.allclose(c.hook(525, 53.5, True)[:, 1], 1000-p[:, 1])
    assert np.all(np.diff(p[:, 0]) >= 0)
    with pytest.raises(ValueError):
        c.hook(380, 53.5, True)


def test_staggered_paths_include_straight_and_curved_interference():
    a = [np.array([[0,0,0],[100,0,0]])]
    b = [np.array([[40,-100,0],[40,100,0]])]
    assert c.cross_gap(a,b) == pytest.approx(-25)
    assert c.cross_gap(a,[b[0]+[0,0,25]]) == pytest.approx(0)
    assert c.cross_gap(a,[]) is None


def test_column_positions_preserve_count_symmetry_and_routes():
    for size,dia,n,bundle in [(1100,32,8,2),(1250,36,12,1),(1100,36,11,1)]:
        x = c.centres(size,dia,n,bundle)
        assert len(x)==n and np.allclose(x,-np.array(x)[::-1])
        radius = dia/2+12.5
        lanes = c.windows(6,tuple((v-radius,v+radius) for v in x))
        assert min(abs(y-v) for y in lanes for v in x) >= radius
        assert min(np.diff(lanes)) >= 50
        assert min(np.diff(x)) >= dia+max(25,dia)


def test_uls_with_any_tension_still_uses_half():
    from types import SimpleNamespace
    v = np.zeros((5,1,2,6))
    v[1,0,0,1] = 2100
    v[2,0,0,0] = 200
    a = SimpleNamespace(walls=[dict(kind="PIER",member="P")],
                        wall_g=v,wall_e=0*v,
                        names=["ULS_GRAVITY","ESM_ULS_A","ESM_SLS_A","MRSM_ULS_A","MRSM_SLS_A"])
    w = dict(pier="P",thickness_mm=600,length_mm=2000,fck_MPa=45,N_min_kN=-200,V_kN=2100,
             is_shear_use=2100/1920,reference_flags="flag",z_m=0)
    result = c.shear("M1",dict(walls=[w]),a)[0]
    assert result["ULS_exceeds"] and result["ULS_only_trigger_use"] < 1
    w["V_kN"] = 2200
    with pytest.raises(ValueError):
        c.shear("M1",dict(walls=[w]),a)


def test_command_and_starter(tmp_path):
    from components.ui.opensees_studio_run_all import cages480_command
    assert cages480_command(tmp_path)[-4:] == ["-m",c.__name__,str(tmp_path),"--open"]
    f = c.foundation("M3","Column","985",36,1)
    assert f["minimum_depth_mm"] == 1475
    assert f["yielding_sensitivity_mm"] == 1799

def test_project_crossings_and_independent_concentric_rings():
    for size, db, n, bundle in [(1100,36,11,1),(1250,36,12,1),(1100,32,8,2),(1250,36,8,2)]:
        bars = c.column_points(size, db, n, bundle)
        assert len(bars) == 4*(n-1)*bundle
        obstacles = tuple(sorted(set((y-r-12.5,y+r+12.5) for _,y,r in bars)))
        lanes = c.windows(6,obstacles)
        assert min(abs(u-y)-12.5-r for u in lanes for _,y,r in bars) >= 10
        for i,(x,y,_) in enumerate(bars):
            for u,v,_ in bars[:i]:
                assert np.hypot(x-u,y-v)-db >= max(db,25)-1e-6


def test_wall_positions_and_parallel_tails():
    assert c.wall_locations(800,20,11,24)[1][12] == 2086
    assert c.wall_locations(400,32,4,12)[0][0] == 76
    p = np.array([[500., 0., 12.5]])
    assert c.parallel_clearance(p, 0, 500., [50])[0] == 25
    assert c.parallel_clearance(p, 0, 500., [25]) == (0.,-25.)
    assert c.parallel_clearance(p, 0, 500., [49]) == (24.,-1.)
    assert c.wall_locations(1200,25,12,29)[0][1] == 295



def test_independent_wall_intersections_and_stub_alternative():
    verticals = np.array([[0.,0.,12.5],[30.,0.,12.5],[0.,20.,12.5]])
    a = c.vertical_clearances({1:verticals})[0]
    assert a["overlaps"] == 1 and a["spacing_flags"] == 3
    trial = c.stub_option(1100,[1000,950,900,850],verticals,0,1,[-50,0,50])
    assert trial["tangent_past_face_mm"] == 12.5
    assert trial["gross_added_D_kN"] == pytest.approx(4.2)
    assert trial["parallel_surplus_mm"] > 0


def test_linear_requires_complete_sources(tmp_path):
    (tmp_path/"Direct.csv").write_text("layout,state,axis\nM0,ULS,X\n")
    with pytest.raises(ValueError,match="Incomplete linear"):
        c.linear_review([],tmp_path)


def test_cqc_signed_methods_and_storey_reconciliation(tmp_path, monkeypatch):
    import json
    folder = tmp_path/"M0"
    folder.mkdir()
    key = dict(layout="M0",state="ULS",axis="X")
    source = dict(**key,model="m",config="c", **{k:str(folder/k) for k in ("modal","MRSM","ESM")})
    common = dict(model_sha256="m",limit_state="ULS")
    modal = dict(**common,model_config_sha256="c",modal_numeric_sha256="n",returned_modes=1,cumulative_UX_percent=95)
    esm = dict(**common,config_sha256="c",summary={"X":{"design_drift":.01}},
               esm_axes={"X":dict(base_shear_kN=100,seismic_weight_kN=1000,adopted_s=2,eligible=False)})
    mrsm = {"X_E"+code:dict(**common,axis="X",modal_numeric_sha256="n",accidental_eccentricity_sign=sign,
             spectrum_basis={"modal_damping_ratio":.05},combination="CQC",modal_rows=[{"omega_rad_s":3}],
             modal_base_shears_kN=[80],unscaled_modal_base_shear_kN=80,reference_ESM_base_shear_kN=100,
             force_scale=1.25,scaled_modal_base_shear_kN=100,displacement_scale_from_7_5=1,
             mass_participation_percent=95,stories=[dict(story_number=i,design_drift_ratio=.01) for i in range(1,26)])
            for sign,code in [(0,"0"),(1,"plus"),(-1,"minus")]}
    for file,data in [("modal",modal),("ESM",esm),("MRSM",mrsm)]:
        (folder/file).write_text(json.dumps(data))
    floors = [dict(**key,storey=i,ESM_edge_pct=1,MRSM_edge_pct=1) for i in range(1,26)]
    labels = ["ULS_GRAVITY"]+[f"{method}_{state}_{i}" for method in ("ESM","MRSM")
                              for state,n in (("ULS",16),("SLS",8)) for i in range(n)]
    tables = {"Sources.csv":[source],"Storeys.csv":floors,
              "Combinations.csv":[dict(layout="M0",status="SOLVER_OUTPUT",case=x) for x in labels]}
    monkeypatch.setattr(c.q,"read_csv",lambda path: tables[path.name])
    review = tmp_path/"Linear_review"/"saved"
    linear = [dict(**key,Cd=.1,W_kN=1000,T_ESM_s=2,ESM_kN=100,ESM_pct=1,MRSM_pct=1,mass_pct=95,ESM_eligible="False")]
    assert len(c.verify_methods(review,linear)["MethodChecks"]) == 3
    floors[3]["MRSM_edge_pct"] = .99
    with pytest.raises(ValueError,match="MRSM floor"):
        c.verify_methods(review,linear)
    mrsm["X_Eplus"]["modal_base_shears_kN"] = [90]
    (folder/"MRSM").write_text(json.dumps(mrsm))
    with pytest.raises(ValueError,match="raw CQC"):
        c.verify_methods(review,linear)


def test_350_study_extra_corners_and_m4_close_row():
    positions = c.column_points(1250,36,8,2,1)
    assert len(positions) == 60
    for i,(x,y,_) in enumerate(positions):
        assert all(np.hypot(x-u,y-v) >= 72 for u,v,_ in positions[:i])
    bars = c.column_points(1250,32,14,1)
    lanes = c.windows(6,tuple(sorted(set((y-28.5,y+28.5) for _,y,_ in bars))))
    assert min(abs(v-y)-28.5 for v in lanes for _,y,_ in bars) >= 10
