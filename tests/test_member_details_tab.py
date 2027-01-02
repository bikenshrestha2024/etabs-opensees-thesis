"""The tab with strengths, cover, bars, drawings and curves of every member. No solver is started."""
from __future__ import annotations

import tkinter as tk
from concurrent.futures import Future
from pathlib import Path
from tkinter import ttk

import numpy as np
import pytest

from components.nbc105 import member_details as details
from components.ui import member_details_tab as mdt
from components.ui import member_drawings as drawings


class Now:
    """Does the work at once, in place of the worker thread."""

    def submit(self, call, *args):
        done = Future()
        done.set_result(call(*args))
        return done


@pytest.fixture
def tab(tmp_path, monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No display")
    root.withdraw()
    book = ttk.Notebook(root)
    monkeypatch.setattr(mdt, "finished", lambda outputs: [dict(name="run_a", layout="M5", event="Gorkha", orientation="XY", part=1, root=tmp_path), dict(name="run_b", layout="M0", event="Kobe", orientation="YX", part=1, root=tmp_path)])
    monkeypatch.setattr(mdt.member_loops, "folder", lambda root, name, way: tmp_path / name)
    calls = []
    monkeypatch.setattr(mdt.member_loops, "read", lambda place, member, zone, run: calls.append((place.name, member["member"], zone, run)) or None)
    made = mdt.MemberDetails(book, tmp_path, Now())
    made.calls = calls
    yield made
    root.destroy()


def cells(tab):
    return {tuple(tab.data.item(i, "values")[:2]): tab.data.item(i, "values")[2] for i in tab.data.get_children()}


def test_beam_620_uses_selected_law_for_table_and_curves(monkeypatch):
    beam = next(b for b in details.members("M0", "Beam", 1) if b["member"] == "620")
    run = dict(layout="M0", event="Chi-Chi", orientation="YX", part=1)
    for schedule, section, bars, peak in (
            ("earlier", details.running_section(beam), "2Ø36", 46.71875),
            ("latest", details.sections()[beam["start"]], "5Ø25", 46.54144)):
        law = details.curves()["sections"][section["id"]]
        core = dict(fco_MPa=36, fcc_MPa=law["fcc"], eps_cc=law["ecc"], eps_cu=law["ecu"], core_law=["Concrete04", 0, 0, 0, 36000000])
        monkeypatch.setattr(mdt, "installed", lambda *_: (schedule, section, core))
        selected, rows, evidence = mdt.property_rows(beam, "START", run)
        table = {(g, i): value for g, i, value in rows}
        assert selected == schedule and table["Bars", "Top"] == table["Bars", "Bottom"] == bars
        assert table["Run", "Installed section"].startswith("Line bars · " if schedule == "latest" else "Earlier · ")
        assert table["Concrete", "Concrete04 initial tangent"] == "36,000 MPa"
        assert table["Concrete", "Reference elastic modulus"] == "33,541 MPa"
        shown = dict(beam, schedule=selected, **evidence)
        assert drawings.core_of(shown)["fcc"] == pytest.approx(peak, abs=1e-5)
        assert np.allclose(drawings.calculated(shown)[1], details.section_loop(section["id"])["moment"])


def test_earlier_unlisted_zone_has_no_substitute_curve(monkeypatch):
    beam = details.members("M0", "Beam", 1)[0]
    section = dict(details.running_section(beam), id="unlisted")
    core = dict(fco_MPa=36, fcc_MPa=57.70884, eps_cc=.00803, eps_cu=.01030, core_law=["Concrete04", 0, 0, 0, 36000000])
    monkeypatch.setattr(mdt, "installed", lambda *_: ("earlier", section, core))
    run = dict(layout="M0", event="Loma Prieta", orientation="XY", part=1)
    schedule, rows, evidence = mdt.property_rows(beam, "START", run)
    assert any(v.startswith("Unavailable") for _, _, v in rows)
    shown = dict(beam, schedule=schedule, **evidence)
    assert drawings.core_of(shown) is None
    loop = dict(x=[0, .001], y=[0, 20], xlabel="Curvature", ylabel="Moment", run="early", where="start")
    ax = drawings.figure(shown, "M0", "Hysteresis", loop=loop).axes[0]
    assert [x.get_text() for x in ax.get_legend().get_texts()] == ["Earthquake run early, start"]


def test_cover_and_strengths_fit_after_narrowing_the_pane(tab):
    from tkinter import font
    tab.open()
    original = list(tab.properties)
    assert any(i == "Drawn hoop cover" and "sides" in v for g, i, v in original)
    for width in (590, 450, 790):
        tab._fit_table(width)
        pieces = {}
        face = font.Font(tab.data, font=ttk.Style(tab.data).lookup("Treeview", "font") or "TkDefaultFont")
        for item, row in tab.cells.items():
            columns = pieces.setdefault(row, [[], [], []])
            for k, (label, text) in enumerate(zip(("Group", "Item", "Value"), tab.data.item(item, "values"))):
                assert face.measure(text) <= tab.data.column(label, "width") - 12
                columns[k].append(text)
        assert [tuple("".join(c).replace(" ", "") for c in cols) for cols in pieces.values()] == [
            tuple(c.replace(" ", "") for c in r) for r in original]


def test_table_distinguishes_frame_core_wall_ends_and_coupling_hinge():
    def values(family):
        first = details.members("M0", family, 1)[0]
        return {i: v for g, i, v in mdt.property_rows(first, "START", None)[1] if g == "Concrete"}
    beam = values("Beam")
    assert beam["Confined strength inside the hoops"].startswith("46.541 MPa")
    assert "0.4928 %" in beam["Strain at the strength"] and "0.8519 %" in beam["Strain limit"]
    assert "cover and web" in values("Shear wall")["Cylinder strength, unconfined"]
    coupling = values("Coupling beam")
    assert "Shear hinge" in coupling["Cylinder strength, unconfined"]
    assert "Confined strength inside the hoops" not in coupling


def test_recorded_table_has_source_location_axis_and_signed_sample_extrema():
    recorded = dict(x=[.001, -.002, .003], y=[20., -30., 50.], xlabel="Local Z curvature (1/km)",
                    ylabel="Moment (kN·m)", scale=1000, axis="Z", where="lower end, I, local Z",
                    axial_kN=(-908., -902.), tag=801, time_s=[0., .25, .5], samples=3,
                    source="Member_History.f32", run="M0 Test XY")
    text = " ".join(" ".join(row) for row in mdt._recorded_rows(recorded))
    for item in ("Member_History.f32", "3 samples", "lower end", "801", "Local Z", "1/km", "kN·m",
                 "-2 at 0.25", "-30 at 0.25", "50 at 0.5", "-908", "tension positive"):
        assert item in text


def test_wall_distinguishes_assigned_law_from_drawn_hoops(monkeypatch):
    wall = details.members("M5", "Shear wall", 1)[0]
    run = dict(layout="M5", event="Test", orientation="XY", part=1)
    for match in (True, False):
        monkeypatch.setattr(mdt, "_wall_match", lambda *_: match)
        _, rows, attrs = mdt.property_rows(wall, "START", run)
        text = " ".join(" ".join(row) for row in rows)
        assert "two-hoop" in text and ("Assigned wall end law" in text) == match
        assert attrs["wall_assignment"] == ("Assigned" if match else "Reference")


def test_damper_table_names_velocity_and_design_target():
    damper = details.members("M2", "Damper", 13)[0]
    text = " ".join(" ".join(row) for row in mdt.property_rows(damper, "START", None)[1])
    assert "sign(v)" in text and "dashpot" in text and "target" in text and "Rated force" not in text


def test_every_family_can_be_chosen_and_shows_its_strengths(tab):
    tab.open()
    assert tuple(tab.boxes["Type"]["values"]) == details.FAMILIES and {"Steel brace", "Damper"} < set(details.FAMILIES)      # also in M0, which has neither
    found = cells(tab)
    assert found["Concrete", "Cube strength (grade)"] == "45 MPa (M45)" and found["Concrete", "Cylinder strength, unconfined"].startswith("36 MPa")
    assert ("Concrete", "Confined strength inside the hoops") in found and ("Cover", "Clear cover to the hoop") in found
    tab.choose(Layout="M5")
    assert "Steel brace" in tab.boxes["Type"]["values"]
    tab.choose(Type="Steel brace")
    assert cells(tab)["Size", "Round tube"] == "406.4 × 20 mm" and tab.values["Storey"].get() == "13"


def test_the_choices_follow_the_layout_and_the_type(tab):
    tab.open()
    tab.choose(Layout="M6", Type="Damper", Storey="25")
    names = tab.boxes["Member"]["values"]
    assert set(names) == {m["member"] for m in details.members("M6", "Damper", 25)} and str(tab.boxes["Zone"]["state"]) == "disabled"
    tab.choose(Layout="M0")                                                   # no dampers here, so the first type is shown
    assert tab.values["Type"].get() == "Beam" and str(tab.boxes["Zone"]["state"]) == "readonly"
    assert "M0 has no damper" in tab.note.cget("text")


@pytest.mark.parametrize("layout, family, shown", [("M0", "Steel brace", "M1"), ("M0", "Damper", "M2"), ("M3", "Damper", "M4"), ("M5", "Damper", "M6"), ("M4", "Steel brace", "M4")])
def test_braces_and_dampers_can_be_chosen_from_every_layout(tab, layout, family, shown):
    """The user on 31 December 2026: "why was braces and FVD removed". The list always has them and goes to the nearest layout that has them too."""
    if details.members(layout, family):
        shown = layout
    tab.open()
    tab.choose(Layout=layout)
    tab.choose(Type=family)
    assert (tab.values["Layout"].get(), tab.values["Type"].get()) == (shown, family) and tab.member()["family"] == family
    assert (f"{layout} has no {family.lower()}" in tab.note.cget("text")) == (layout != shown)
    tab.choose(Storey=tab.values["Storey"].get())
    assert "has no" not in tab.note.cget("text")                              # said once


def mouse(tab, name, ax, at=(.5, .5), **more):
    from matplotlib.backend_bases import MouseEvent

    x, y = ax.transAxes.transform(at)
    tab.canvas.callbacks.process(name, MouseEvent(name, tab.canvas, x, y, **more))


def panel(tab, name):
    return next(ax for ax in tab.figure.axes if ax.get_label() == name)


def test_the_wheel_zooms_the_drawing_under_the_pointer(tab):
    """The user on 31 December 2026: "allow zoom in out also on images, 3d"."""
    tab.open()
    tab.canvas.draw()
    section, side = panel(tab, "Section"), panel(tab, "Side view")
    other = side.get_xlim()
    mouse(tab, "scroll_event", section, step=1)
    tab.canvas.draw()
    place = lambda: section.transData.inverted().transform(section.transAxes.transform((.3, .4)))
    first, spot = np.ptp(section.get_xlim()), place()
    mouse(tab, "scroll_event", section, (.3, .4), step=1)
    tab.canvas.draw()
    assert np.ptp(section.get_xlim()) == pytest.approx(first / mdt.Hand.STEP, rel=1e-3) and side.get_xlim() == other
    assert place() == pytest.approx(spot, abs=1.)                             # the place under the pointer stays
    assert all(t.get_clip_on() for t in section.texts)                        # words do not run into the next drawing
    mouse(tab, "scroll_event", section, (.3, .4), step=-1)
    assert np.ptp(section.get_xlim()) == pytest.approx(first, rel=1e-3)


def test_the_3d_view_zooms_and_turns(tab):
    tab.open()
    tab.canvas.draw()
    solid = panel(tab, "3D bars")
    wide, angle, bars = np.ptp(solid.get_xlim()), solid.azim, solid.collections[0].get_linewidth()[0]
    mouse(tab, "scroll_event", solid, step=1)
    assert np.ptp(solid.get_xlim()) == pytest.approx(wide / mdt.Hand.STEP) and solid.collections[0].get_linewidth()[0] == pytest.approx(bars * mdt.Hand.STEP)
    mouse(tab, "button_press_event", solid, button=1)
    mouse(tab, "motion_notify_event", solid, (.8, .5), button=1, buttons=[1])
    mouse(tab, "button_release_event", solid, (.8, .5), button=1)
    assert solid.azim != angle


def test_a_drag_moves_a_drawing_and_the_buttons_zoom_it(tab):
    tab.open()
    tab.choose(View="Side view")
    tab.canvas.draw()
    ax = panel(tab, "Side view")
    whole = ax.get_xlim()
    tab.closer()
    near = ax.get_xlim()
    assert np.ptp(near) == pytest.approx(np.ptp(whole) / mdt.Hand.STEP)
    mouse(tab, "button_press_event", ax, button=1)
    mouse(tab, "motion_notify_event", ax, (.7, .5), button=1, buttons=[1])
    mouse(tab, "button_release_event", ax, (.7, .5), button=1)
    held = ax.get_xlim()
    assert held[0] < near[0] and np.ptp(held) == pytest.approx(np.ptp(near))
    mouse(tab, "motion_notify_event", ax, (.2, .5))
    assert ax.get_xlim() == held                                              # nothing moves after the button is up
    tab.farther()
    assert np.ptp(ax.get_xlim()) == pytest.approx(np.ptp(whole))
    tab.whole()
    assert panel(tab, "Side view").get_xlim() == whole


def test_a_double_click_shows_one_drawing_large_and_back(tab):
    tab.open()
    tab.canvas.draw()
    mouse(tab, "button_press_event", panel(tab, "3D bars"), button=1, dblclick=True)
    assert tab.values["View"].get() == "3D bars" and len(tab.figure.axes) == 1
    tab.canvas.draw()
    mouse(tab, "button_press_event", tab.figure.axes[0], button=1, dblclick=True)
    assert tab.values["View"].get() == "Overview"


def test_a_storey_stays_when_only_the_layout_changes(tab):
    tab.open()
    tab.choose(Type="Column", Storey="7")
    name = tab.values["Member"].get()
    tab.choose(Layout="M4")
    assert (tab.values["Storey"].get(), tab.values["Member"].get()) == ("7", name)


def test_only_finished_runs_of_the_layout_are_offered(tab):
    tab.open()
    assert list(tab.boxes["Earthquake run"]["values"]) == [mdt.NO_RUN, "M0 Kobe YX"]
    tab.choose(Layout="M5", Type="Beam", View="Hysteresis")
    assert tab.values["Earthquake run"].get() == mdt.NO_RUN and not tab.calls
    tab.choose(**{"Earthquake run": "M5 Gorkha XY"})
    assert tab.calls[-1][0] == "run_a" and tab.calls[-1][2:] == ("START", "M5 Gorkha XY")
    assert "no record" in tab.note.cget("text")


def test_nothing_is_drawn_before_the_tab_is_opened(tab):
    assert tab.canvas is None and not tab.data.get_children()


def test_the_sheet_scales_with_the_window(tab):
    tab.open()
    for width, height in ((1000, 600), (1500, 800), (700, 700)):
        tab.fit(tab.figure, tab.canvas, drawings.SHEET["Overview"], width, height)
        inches = tab.figure.get_size_inches()
        assert tab.figure.dpi * inches[0] == pytest.approx(width) and tab.figure.dpi * inches[1] == pytest.approx(height)
        assert inches[0] >= 9.8 - 1e-6 and inches[1] >= 8.6 - 1e-6           # never less room than the drawings need


def test_the_picture_can_be_saved(tab, tmp_path):
    tab.open()
    tab.choose(View="Section")
    target = tmp_path / "beam.png"
    tab.save(target)
    assert target.stat().st_size > 5000


def test_the_report_opens_from_the_tab(tab, monkeypatch):
    opened = []
    monkeypatch.setattr(mdt.os, "startfile", opened.append, raising=False)
    tab.report("xlsx"), tab.report("docx")
    assert [Path(p).name for p in opened] == ["Member_Details_M0-M6.xlsx", "Member_Details_M0-M6.docx"] and all(Path(p).is_file() for p in opened)
    monkeypatch.setattr(mdt, "REPORT", Path("missing"))
    tab.report("xlsx")
    assert len(opened) == 2 and "not found" in tab.note.cget("text").lower()


@pytest.mark.parametrize("layout, family", [("M0", "Beam"), ("M0", "Shear wall"), ("M0", "Coupling beam"), ("M1", "Steel brace"), ("M2", "Damper")])
def test_every_drawing_of_the_overview_can_be_shown_alone(tab, layout, family):
    tab.open()
    tab.choose(Layout=layout, Type=family)
    for name in [ax.get_label() for ax in tab.figure.axes]:
        tab.enlarge(name)
        assert tab.values["View"].get() != "Overview" and name in [ax.get_label() for ax in tab.figure.axes], name
        tab.enlarge(name)
        assert tab.values["View"].get() == "Overview"


def test_a_drawing_that_fails_never_leaves_the_one_of_another_member(tab, monkeypatch):
    """The table showed a wall along Y beside the drawing of a wall along X."""
    tab.choose(Layout="M0", Type="Shear wall", Storey="1", Member="Y6_Z0-4_X6-12", View="Overview")
    assert tab.canvas is not None and "Y6_Z0-4_X6-12" in tab.figure.texts[0].get_text()
    good = drawings.figure

    def broken(*args):
        raise ValueError("no bars")
    monkeypatch.setattr(drawings, "figure", broken)
    tab.choose(Member="X6_Z0-2.5_X6-8")
    assert tab.canvas is None and "X6_Z0-2.5_X6-8 could not be drawn" in tab.note["text"]
    monkeypatch.setattr(drawings, "figure", good)
    tab.choose(Member="X6_Z0-2.5_X10-14")
    assert tab.canvas is not None and "could not" not in tab.note["text"]
