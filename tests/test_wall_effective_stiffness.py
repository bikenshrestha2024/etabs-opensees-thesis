"""NBC 105:2025 Table 3-1 wall stiffness factor used by the elastic builder."""
import pytest

from components.model.wall_effective_stiffness import (
    BASES, DEFAULT_NEW_EXPORT_BASIS, wall_stiffness_factor)
from components.nbc105.constants import NBC105_TABLE_3_1_FLEXURAL as T31
from components.validation.stiffness_sensitivity import as_built_from_config


def test_factors_come_from_table_3_1():
    assert wall_stiffness_factor("GROSS", "ULS") == 1.0
    assert wall_stiffness_factor("NBC_TABLE_3_1_CRACKED", "ULS") == T31["wall_cracked"][0] == 0.5
    assert wall_stiffness_factor("NBC_TABLE_3_1_CRACKED", "SLS") == T31["wall_cracked"][1] == 0.7
    assert wall_stiffness_factor("NBC_TABLE_3_1_UNCRACKED", "ULS") == T31["wall_uncracked"][0] == 0.8
    assert wall_stiffness_factor("NBC_TABLE_3_1_UNCRACKED", "SLS") == T31["wall_uncracked"][1] == 0.9


def test_default_and_rejections():
    assert DEFAULT_NEW_EXPORT_BASIS == "NBC_TABLE_3_1_CRACKED" and DEFAULT_NEW_EXPORT_BASIS in BASES
    with pytest.raises(ValueError):
        wall_stiffness_factor("HALF", "ULS")
    with pytest.raises(ValueError):
        wall_stiffness_factor("GROSS", "SERVICE")


def test_sensitivity_reads_the_built_wall_factor():
    cfg = {"slab_bending_factor": .25, "slab_bending_factor_sls": .35}
    assert as_built_from_config(cfg)["wall"] == 1.0  # saved exports without the setting stay gross
    cfg["wall_flexural_stiffness_basis"] = "NBC_TABLE_3_1_CRACKED"
    assert as_built_from_config(cfg)["wall"] == 0.5
    assert as_built_from_config(cfg, "SLS")["wall"] == 0.7


def test_builder_scales_wall_e_and_reports_the_basis():
    import inspect
    from components.model import assembly
    src = inspect.getsource(assembly.build_complete_model)
    assert "net_concrete(p['E'],p['thickness'],plate)" in src          # the concrete beside the plate, then the cracked factor
    assert "wall_E*wall_stiffness_factor" in src
    assert "wall_flexural_stiffness_basis=wall_stiffness_basis" in src


@pytest.fixture
def selected_widths():
    """Two segments on one widened beam, plus an ineligible ordinary beam."""
    def segment(name, width, nodes):
        return dict(category="BEAM", object=name, nodes=nodes,
                    physical_width_m=width/1000, physical_depth_m=1.05,
                    properties=dict(section=f"Beam {width}*1050", E=3e7, J=.05))

    from components.model.common_sections import FIRST_SCHEDULE
    beams = [segment("1", 800, [1, 2]), segment("1", 800, [2, 3]), segment("2", 650, [4, 5])]
    # Keep the remaining scheduled objects clear of slab edges and column nodes.
    beams.extend(segment(str(i), 650, [2*i+10, 2*i+11]) for i in range(3, 751))
    data = dict(base_z_m=0., nodes={str(i): [i, 0, 4] for i in range(1, 6)},
                frames=beams + [dict(category="COLUMN", nodes=[i, i+10]) for i in (1, 3, 4, 5)],
                shells=[dict(category="FLOOR", nodes=list(ids)) for ids in
                        ((1, 2, 3, 6), (3, 2, 1, 7), (4, 5, 8, 9))])
    cfg = dict(member_scope={"study": FIRST_SCHEDULE}, beam_widths_mm={b["object"]: 800 if b["object"] == "1" else 650 for b in beams},
               section_overrides={"Beam 600*800": dict(assigned_section="Beam 650*1050", width_m=.65, depth_m=1.05)},
               frame_property_overrides={"1": dict(assigned_section="Beam 800*1050", width_m=.8, depth_m=1.05)},
               core_trial=dict(fixed_footprint=True, resize={"beam_m": [.65, 1.05]},
                               compatibility_candidates=["1"], beam_shell_objects=["W"]))
    return cfg, data


def test_selective_torsion_rechecks_every_segment_and_releases(selected_widths):
    from components.model.wall_effective_stiffness import torsion_trial

    cfg, data = selected_widths
    assert torsion_trial(cfg, data) == {"1": .1}
    data["frames"][1]["release_j"] = True
    with pytest.raises(ValueError, match="candidate"):
        torsion_trial(cfg, data)


@pytest.mark.parametrize("fault", ["no_map", "extra", "missing", "off_grid", "override", "unlisted", "segment", "depth"])
def test_selective_torsion_refuses_stale_assignments(selected_widths, fault):
    from components.model.wall_effective_stiffness import torsion_trial

    cfg, data = selected_widths
    if fault == "no_map":
        cfg.pop("beam_widths_mm")
    elif fault == "extra":
        cfg["beam_widths_mm"]["unknown"] = 650
    elif fault == "missing":
        cfg["beam_widths_mm"].pop("2")
    elif fault == "off_grid":
        cfg["beam_widths_mm"]["1"] = 801
    elif fault == "override":
        cfg["frame_property_overrides"]["1"]["width_m"] = .75
    elif fault == "unlisted":
        cfg["frame_property_overrides"]["2"] = dict(cfg["frame_property_overrides"]["1"])
    elif fault == "segment":
        data["frames"][1]["properties"]["section"] = "Beam 650*1050"
    else:
        data["frames"][2]["physical_depth_m"] = 1.
    with pytest.raises(ValueError, match="width|override"):
        torsion_trial(cfg, data)


@pytest.fixture
def depth_schedule(selected_widths):
    cfg, data = selected_widths
    cfg["member_scope"]["study"] = "Depth650_4000"
    cfg["beam_depths_mm"] = dict.fromkeys(cfg["beam_widths_mm"], 1050)
    cfg["beam_depths_mm"]["1"] = 1150
    cfg["beam_widths_mm"]["1"] = 1100
    cfg["frame_property_overrides"]["1"] = dict(assigned_section="Beam 1100*1150", width_m=1.1, depth_m=1.15)
    for frame in data["frames"][:2]:
        frame.update(physical_width_m=1.1, physical_depth_m=1.15)
        frame["properties"]["section"] = "Beam 1100*1150"
    return cfg, data


def test_variable_depth_rechecks_the_full_object(depth_schedule):
    from components.model.wall_effective_stiffness import torsion_trial

    cfg, data = depth_schedule
    assert torsion_trial(cfg, data) == {"1": .1}
    data["frames"][1]["physical_depth_m"] = 1.05
    with pytest.raises(ValueError, match="depth"):
        torsion_trial(cfg, data)


def test_depth_change_without_width_change_needs_an_override(depth_schedule):
    from components.model.wall_effective_stiffness import torsion_trial

    cfg, data = depth_schedule
    cfg["beam_depths_mm"]["2"] = 1150
    data["frames"][2]["physical_depth_m"] = 1.15
    data["frames"][2]["properties"]["section"] = "Beam 650*1150"
    with pytest.raises(ValueError, match="override"):
        torsion_trial(cfg, data)
    cfg["frame_property_overrides"]["2"] = dict(assigned_section="Beam 650*1150", width_m=.65, depth_m=1.15)
    assert torsion_trial(cfg, data) == {"1": .1}


@pytest.mark.parametrize("level", [12, 13, 24, 25])
def test_shorter_truss_storeys_keep_both_transfer_levels_gross(depth_schedule, level):
    from components.model.wall_effective_stiffness import torsion_trial

    cfg, data = depth_schedule
    elevations = [4*i - .2*(i >= 13) - .2*(i >= 25) for i in range(1, 26)]
    data["diaphragms"] = [dict(master_xyz=[0, 0, z]) for z in elevations]
    for node in data["nodes"].values():
        node[2] = elevations[level-1]
    with pytest.raises(ValueError, match="candidate"):
        torsion_trial(cfg, data)


@pytest.mark.parametrize("fault", ["missing", "omitted", "extra", "too_wide", "override", "unselected"])
def test_variable_depth_rejects_inconsistent_sections(depth_schedule, fault):
    from components.model.wall_effective_stiffness import torsion_trial

    cfg, data = depth_schedule
    if fault == "missing":
        cfg.pop("beam_depths_mm")
    elif fault == "omitted":
        cfg["beam_depths_mm"].pop("2")
    elif fault == "extra":
        cfg["beam_depths_mm"]["751"] = 1050
    elif fault == "too_wide":
        cfg["beam_depths_mm"]["1"] = 1050
        cfg["frame_property_overrides"]["1"].update(assigned_section="Beam 1100*1050", depth_m=1.05)
        for frame in data["frames"][:2]:
            frame["physical_depth_m"] = 1.05
            frame["properties"]["section"] = "Beam 1100*1050"
    elif fault == "override":
        cfg["frame_property_overrides"]["1"]["depth_m"] = 1.05
    else:
        data["frames"][2]["physical_depth_m"] = 1.15
    with pytest.raises(ValueError):
        torsion_trial(cfg, data)
