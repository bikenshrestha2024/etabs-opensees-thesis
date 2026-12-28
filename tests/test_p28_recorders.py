"""Regression tests for the isolated P28 observer."""

import pytest

from components.nbc105 import p28_recorders as recorder


def test_requires_unique_insertion_points():
    with pytest.raises(ValueError):
        recorder.instrument("def _esm(): pass")


def test_support_parity_retains_direction_and_checks_all_six_components():
    import numpy as np

    primary = np.column_stack((np.arange(1, 33), np.ones((32, 6))))
    assert recorder.compare_supports(primary[::-1], primary) == (0.0, 0.0)
    for index in range(7):
        changed = primary.copy()
        changed[0, index] = -1
        with pytest.raises(ValueError):
            recorder.compare_supports(changed, primary)
    with pytest.raises(ValueError):
        recorder.compare_supports(primary[:-1], primary)


def test_static_instrument_preserves_solve_and_order():
    original = """def _esm():
        np.savetxt(folder/"ULS_gravity_supports.csv", reactions)
        u,reactions = solve()
        lateral = u-cache[d, l]
"""
    updated = recorder.instrument(original)
    assert updated.index("ULS_gravity_domain") < updated.index("ULS_gravity_supports")
    assert (
        updated.index("solve()")
        < updated.index('name+"_domain')
        < updated.index("lateral =")
    )
    assert updated.count("solve()") == 1
    assert "_spectrum" not in updated
    with pytest.raises(ValueError):
        recorder.instrument(original * 2)


def test_overlapping_modal_element_tag_fails(tmp_path):
    import numpy as np

    for state in ("uls", "sls"):
        for axis in "XY":
            for ecc in ("E0", "Eplus", "Eminus"):
                np.savez_compressed(
                    tmp_path / f"{state}_{axis}_{ecc}_elements.npz",
                    tags=[1, 2],
                    sizes=[12, 24],
                    global_end_forces=np.zeros(36),
                )
    assert recorder._modal(tmp_path, np.asarray([1, 2])) == 12
    np.savez_compressed(
        tmp_path / "uls_Y_Eplus_elements.npz",
        tags=[2, 2],
        sizes=[12, 24],
        global_end_forces=np.zeros(36),
    )
    with pytest.raises(ValueError):
        recorder._modal(tmp_path, np.asarray([1, 2]))


def test_vector_width_check_follows_unsorted_tags():
    import numpy as np

    block = {"tags": np.asarray([300, 10]), "sizes": np.asarray([30, 12])}
    recorder.check_size(block, np.asarray([12, 30]))
    with pytest.raises(ValueError):
        recorder.check_size(block, np.asarray([30, 12]))


def test_parity_distinguishes_preloads_and_checks_physical_supports(tmp_path):
    import numpy as np

    primary = tmp_path / "batch/M0"
    folder = tmp_path / "recorders/M0"
    for path in (primary, folder):
        path.mkdir(parents=True)
    (tmp_path / "M0_Nodes.csv").write_text(
        "node,role\n" + "".join(f"{i},support\n" for i in range(1, 33))
    )
    inputs = {
        "liveWeight": 64,
        "fullWeight": 384,
        "strengthGravity": [1.2, 1.5],
        "preloadWeight": 339.2,
        "schedule": {},
    }
    loads = {"gravity": 384, "ULS_gravity": 480}
    for state, count in (("uls", 24), ("sls", 8)):
        keys = [f"{state}_{i}" for i in range(count)]
        inputs["schedule"][state] = [[k, "X", 1, 1, 1, 0.5] for k in keys]
        loads.update(dict.fromkeys(keys, 352))
        loads[f"{state}_preload"] = 339.2
        for path in (primary, folder):
            (path / f"{state}_static.csv").write_text("case\n" + "\n".join(keys))
    data = np.column_stack((np.arange(1, 33), np.zeros((32, 6))))
    for case, weight in loads.items():
        (folder / f"{case}_domain.npz").touch()
        data[:, 3] = weight / 32
        np.savetxt(folder / f"{case}_supports.csv", data, delimiter=",")
        if not case.endswith("preload"):
            np.savetxt(primary / f"{case}_supports.csv", data, delimiter=",")
    checks = list(recorder._parity(primary, folder, inputs, "M0"))
    assert sum(row["comparison"] == "6DOF" for row in checks) == 34
    assert max(abs(r["balance_error_kN"]) for r in checks) < 1e-8
    for col in (0, 3):
        bad = data.copy()
        bad[0, col] += 100
        np.savetxt(folder / "sls_preload_supports.csv", bad, delimiter=",")
        with pytest.raises(ValueError, match="support set or vertical balance"):
            list(recorder._parity(primary, folder, inputs, "M0"))
