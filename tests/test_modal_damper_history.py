"""Dampers in the modal time history: closed forms, the direct OpenSees solution, energy, project copy and tables."""
import csv
import json

import numpy as np
import pytest

from components.linear_time_history import modal_history as modal
from components.nonlinear_time_history import modal_damper_history as dampers
from components.shared import component_history as history
from tests.test_component_history import DT, _archives, _direct, _domain, _ground, tower  # noqa: F401 (fixture)
from tests.test_component_transfer import building, ops  # noqa: F401 (fixture)


def _link(name, i, j, *, group="C", K=2.0e5, cd=300.0, alpha=0.4):
    return dict(object=name, group=group, storey=1, bay="", axis="X", node_i=i, node_j=j, K_kN_per_m=K, Cd_kN_s_per_m_pow_alpha=cd, alpha=alpha)


LINKS = [_link("a", 1000, 1106), _link("b", 1006, 1100), _link("c", 1, 1100, group="D", cd=200.0), _link("d", 7, 1106, group="D", cd=200.0),
         _link("e", 1100, 1206, group="E", cd=250.0)]


def _single(elongation, omega, mass, stiffness, cd, alpha, dt, zeta=0.0, flexibility=0.0):
    return dampers.solve_links(elongation[:, None], np.ones((1, 1)), [omega], zeta, [mass], np.full((1, 1), flexibility), [stiffness], [cd], [alpha], dt)


# ---------------------------------------------------------------- one oscillator

def test_a_linear_dashpot_adds_its_damping_ratio():
    omega, mass, dt = 3.0, 50.0, 0.001
    a = modal.refine(_ground(600)[:, 0], DT, dt)[0]
    c = 2 * 0.12 * omega * mass
    without = modal.oscillators([omega], 0.03, a, dt)[0][:, 0]
    solved = _single(without, omega, mass, 1.0e9, c, 1.0, dt, zeta=0.03)
    D, V, A = modal.oscillators([omega], 0.15, a, dt)
    assert np.allclose(without + solved["q"][:, 0], D[:, 0], atol=2e-5 * np.abs(D).max())
    assert np.allclose(solved["force"][:, 0], c * V[:, 0], atol=2e-3 * c * np.abs(V).max())
    base = modal.oscillators([omega], 0.03, a, dt)
    assert np.allclose(base[2][:, 0] + solved["a"][:, 0], A[:, 0], atol=2e-3 * np.abs(A).max())


def test_the_maxwell_link_follows_its_own_equation():
    """A given elongation history and no building: compare with a tight solution of K(e - s) = C s'^alpha."""
    from scipy.integrate import solve_ivp
    K, cd, alpha, dt = 3.6e5, 5000.0, 0.4, 0.0005
    t = np.arange(4001) * dt
    e = 0.02 * np.sin(4.0 * t) + 0.006 * np.sin(11.0 * t)
    solved = _single(e, 1.0, 1.0e30, K, cd, alpha, dt)
    exact = solve_ivp(lambda x, s: (lambda f: np.sign(f) * (np.abs(f) / cd) ** (1 / alpha))(K * (0.02 * np.sin(4.0 * x) + 0.006 * np.sin(11.0 * x) - s)),
                      (0, t[-1]), [0.0], t_eval=t, method="LSODA", rtol=1e-10, atol=1e-13).y[0]
    assert np.allclose(solved["slip"][:, 0], exact, atol=2e-4 * np.abs(exact).max())
    assert np.allclose(solved["force"][:, 0], K * (e - solved["slip"][:, 0]), atol=1e-6 * np.abs(solved["force"]).max())
    assert np.allclose(np.abs(solved["force"][:, 0]), cd * np.abs(solved["rate"][:, 0]) ** alpha, rtol=1e-6)


def test_energy_balance_and_second_order_step_error():
    omega, mass, K, cd = 4.0, 80.0, 5.0e4, 60.0
    a = _ground(500)[:, 0]
    results = {}
    for parts in (1, 2, 8):
        fine, dt = modal.refine(a, DT, DT / parts)
        base = modal.oscillators([omega], 0.0, fine, dt)
        solved = _single(base[0][:, 0], omega, mass, K, cd, 0.4, dt)
        q, v, f = base[0][:, 0] + solved["q"][:, 0], base[1][:, 0] + solved["v"][:, 0], solved["force"][:, 0]

        def work(p, dt=dt):
            return np.r_[0.0, 0.5 * dt * np.cumsum(p[1:] + p[:-1])]
        stored = 0.5 * mass * v ** 2 + 0.5 * mass * omega ** 2 * q ** 2 + 0.5 * f ** 2 / K
        lost = work(f * solved["rate"][:, 0])
        given = work(-mass * fine * v)
        assert lost[-1] > 0.3 * np.abs(given).max()
        results[parts] = (f[::parts], np.abs(stored + lost - given).max() / np.abs(given).max())
    assert results[8][1] < 1e-4 and results[1][1] < 5e-3
    errors = [np.abs(results[n][0] - results[8][0]).max() / np.abs(results[8][0]).max() for n in (1, 2)]
    assert errors[0] < 0.01 and errors[1] < 0.45 * errors[0]


# ---------------------------------------------------------------- small building

def _add_dampers(links):
    from components.sections.devices import add_fvd_link, define_fvd_material
    for k, link in enumerate(links, 1):
        define_fvd_material(ops, material_tag=900 + k, K=link["K_kN_per_m"], Cd=link["Cd_kN_s_per_m_pow_alpha"], alpha=link["alpha"])
        add_fvd_link(ops, element_tag=900 + k, i_node=link["node_i"], j_node=link["node_j"], material_tag=900 + k)


def test_damped_building_equals_the_direct_opensees_solution(tower, tmp_path):  # noqa: F811
    """Peaks of every channel, with all modes and with two modes replaced by their static response to the damper forces."""
    ground, alpha, parts = 2.5 * _ground(161), 0.6, 4
    _domain(tower)
    recorder = history.StepRecorder(ops, tower, tmp_path / "direct", "T", case="TOY", state="ULS", method="NLTHA_DIRECT", basis="CHANGE")
    _add_dampers(LINKS)
    force, keep = [], recorder.step

    def step_and_read(acceleration):
        keep(acceleration)
        force.append([(ops.basicForce(901 + k) or [0.0])[0] for k in range(len(LINKS))])
    recorder.step = step_and_read
    direct = _direct(tower, None, rayleigh=(alpha, 0.0), ground=ground, substeps=parts, recorder=recorder)
    direct.history.close()
    force, step = np.array(force), DT / parts
    fine = np.column_stack([modal.refine(ground[:, k], DT, step)[0] for k in (0, 1)])
    for modes in (6, 4):
        folder = tmp_path / str(modes)
        folder.mkdir()
        omega = _archives(tower, folder, modes, links=LINKS)
        model = dampers.DampedModel(folder, LINKS)
        zeta = alpha / (2 * model.omega)
        solved = [modal.oscillators(model.omega, zeta, fine[:, k], step) for k in (0, 1)]
        tracker, _ = modal.run_case(model, model.motions(solved, fine, step, zeta, label=("T", "XY")), fine, step)
        plain, _ = modal.run_case(modal.ModalModel(folder), solved, fine, step)
        assert np.abs(force).max() > 50.0 and np.abs(model.last["force"][::parts] - force).max() < 0.03 * np.abs(force).max()
        changed = 0
        for name, t in model.layout.items():
            a, b, c = direct.tracker.absolute(name), tracker.absolute(name), plain.absolute(name)
            for k, channel in enumerate(t["channels"]):
                if modes < 6 and channel.startswith("total_accel"):
                    continue
                limit = 0.07 if modes < 6 and channel.endswith("_per_s") else 0.03  # truncated modes have no velocity from the ground
                assert np.allclose(b[:, k], a[:, k], atol=limit * a[:, k].max() + 1e-6), (modes, name, channel)
                changed += np.abs(c[:, k] - a[:, k]).max() > 0.1 * a[:, k].max() > 0
        assert changed > 20 and omega[3] > 1.5 * omega[2]  # without the dampers the answers differ clearly
        assert [row["object"] for row in model.cases] == ["a", "b", "c", "d", "e"] and all(row["energy_kJ"] > 0 for row in model.cases)


def test_suite_writes_the_damper_demand(tower, tmp_path):  # noqa: F811
    _archives(tower, tmp_path, 6, links=LINKS)
    motion = _ground(200)
    records = [dict(event=f"E{i}", folder=f"E{i}", dt=DT, a=[motion[:, 0] * (1 + 0.1 * i), motion[:, 1]]) for i in range(8)]
    peaks = {}
    for factor in (1.0, 1.15):
        out = tmp_path / f"{factor}"
        result = modal.run_suite(tmp_path, out, records=records, r_mu=1.0, case_tables=False, progress=lambda text: None, dampers=LINKS, cd_factor=factor)
        assert result["info"]["method"] == "NLTHA_MODAL_DAMPERS" and result["info"]["cd_factor"] == factor
        with (out / "ULS_Damper_Suite.csv").open(encoding="utf-8-sig", newline="") as stream:
            suite = list(csv.DictReader(stream))
        with (out / "ULS_Damper_Cases.csv").open(encoding="utf-8-sig", newline="") as stream:
            cases = list(csv.DictReader(stream))
        assert len(suite) == 5 and len(cases) == 5 * 16
        largest = [max(float(r["force_kN"]) for r in cases if r["object"] == "a" and r["event"] == f"E{i}") for i in range(8)]
        assert float(suite[0]["force_kN_mean"]) == pytest.approx(np.mean(largest), rel=1e-5)
        assert float(suite[0]["force_kN_max"]) == pytest.approx(max(largest), rel=1e-5) and suite[0]["force_kN_max_event"] == "E7"
        peaks[factor] = float(suite[0]["force_kN_mean"])
    assert 1.0 < peaks[1.15] / peaks[1.0] < 1.15
    with pytest.raises(ValueError, match="different dampers"):
        dampers.DampedModel(tmp_path, LINKS[:-1])
    _archives(tower, tmp_path, 6)
    with pytest.raises(ValueError, match="no damper positions"):
        dampers.DampedModel(tmp_path, LINKS)


# ---------------------------------------------------------------- project copy

def _project(folder):
    nodes, frames, number = {}, [], 0
    for z in (0.0, 3.8, 7.6):
        for x in range(-6, 31, 6):
            for y in range(0, 19, 6):
                number += 1
                nodes[str(number)] = [float(x), float(y), z]
    at = {tuple(p): int(n) for n, p in nodes.items()}

    def cross(a, b, z):
        for low, high in ((a, b), (b, a)):
            frames.append(dict(object=str(100 + len(frames)), category="BRACE", nodes=[at[(*low, z)], at[(*high, z + 3.8)]], properties=dict(A=0.02, E=2.1e8)))
    for z in (0.0, 3.8):
        for x in (-6.0, 0.0, 18.0, 24.0):
            for y in (6.0, 12.0):
                cross((x, y), (x + 6.0, y), z)
        for x in (6.0, 12.0, 18.0):
            for y in (0.0, 12.0):
                cross((x, y), (x, y + 6.0), z)
    data = dict(nodes=nodes, frames=frames, diaphragms=[dict(master_xyz=[12.0, 9.0, 3.8 * k], storey_number=k) for k in (1, 2)])
    folder.mkdir()
    (folder / dampers.DATA_FILE).write_text(json.dumps(data), encoding="utf-8")
    (folder / "OpenSees_Analysis_Results").mkdir()
    return data


def test_the_prepared_project_softens_only_the_damper_bays(tmp_path):
    source, target = tmp_path / "source", tmp_path / "target"
    before = _project(source)
    kept = (source / dampers.DATA_FILE).read_bytes()
    rows = dampers.prepare_project(source, target, storeys=(1, 2), stiffness=3.6e5, cd=dict(C=6283.0, D=5471.0, E=5471.0, F=5471.0), alpha=0.4)
    assert (source / dampers.DATA_FILE).read_bytes() == kept and not (target / "OpenSees_Analysis_Results").exists()
    assert len(rows) == 40 and rows == dampers.read_links(target) and dampers.read_links(source) == []
    count = {g: sum(r["group"] == g for r in rows) for g in "CDEF"}
    assert count == dict(C=8, D=12, E=8, F=12) and {r["Cd_kN_s_per_m_pow_alpha"] for r in rows if r["group"] == "C"} == {6283.0}
    assert {(r["group"], r["storey"], r["axis"]) for r in rows} == {("C", 1, "X"), ("D", 1, "Y"), ("E", 2, "X"), ("F", 2, "Y")}
    after = json.loads((target / dampers.DATA_FILE).read_text(encoding="utf-8"))
    chosen = {r["object"] for r in rows}
    for old, new in zip(before["frames"], after["frames"]):
        factor = dampers.SOFTENING if old["object"] in chosen else 1.0
        assert new["properties"]["A"] == pytest.approx(old["properties"]["A"] * factor) and new["nodes"] == old["nodes"]
    # the bays between the core and the outer frame line, (0,6)-(6,6) and its images, keep their braces
    assert len(before["frames"]) - len(chosen) == 16
    with pytest.raises(FileExistsError):
        dampers.prepare_project(source, target, storeys=(1, 2), stiffness=1.0, cd=1.0, alpha=0.4)
    with pytest.raises(ValueError, match="Expected 20 diagonals"):
        dampers.damper_positions(before, (3,))
