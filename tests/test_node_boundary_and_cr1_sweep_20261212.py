"""Sweep: every registered MP curvature cR1 is a ratio below 1; node-derived wall boundary geometry."""
import json
import hashlib
import pytest
from components.sections import verified_source_values as vsv


def test_every_registered_cr1_is_a_ratio_not_an_absolute_a1():
    bad = {k: vsv.value(k) for k in vsv.keys() if k.lower().endswith("cr1") and ".corr." not in k and not 0 < vsv.value(k) < 1}
    assert not bad, bad


def _synthetic(widths=(0.4, 0.3, 0.3, 0.4), z=(0.0, 3.8)):
    nodes = {}; shells = []; x = 0.0; nid = 1
    xs = [0.0]
    for w in widths:
        xs.append(xs[-1] + w)
    for i, xv in enumerate(xs):
        nodes[str(100 + i)] = [xv, 6.0, z[0]]; nodes[str(200 + i)] = [xv, 6.0, z[1]]
    for i, w in enumerate(widths):
        shells.append(dict(category="SHEAR WALL", object=f"W{i}", nodes=[100 + i, 101 + i, 201 + i, 200 + i],
                           properties=dict(thickness=0.6, property="W")))
    return dict(nodes=nodes, shells=shells)


@pytest.mark.parametrize("k", [1, 2])
def test_boundary_length_equals_outer_mesh_panel_widths(k):
    from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout
    d = _synthetic()
    layout = node_derived_pier_layout(d, "x", end_panels=k)
    assert len(layout["piers"]) == 1
    p = layout["piers"][0]
    expect = (0.4, 0.4) if k == 1 else (0.7, 0.7)
    assert p["start_boundary_m"] == pytest.approx(expect[0]) and p["end_boundary_m"] == pytest.approx(expect[1])


def test_node_derived_manifest_maps_and_is_research_only():
    from components.nonlinear_time_history.wall_boundary_mapping import node_derived_manifest
    r = node_derived_manifest(_synthetic(), "x", end_panels=1)
    assert r["status"].endswith("RESEARCH_ONLY") and r["project_verified"] is False
    assert len(r["panels"]) == 2
