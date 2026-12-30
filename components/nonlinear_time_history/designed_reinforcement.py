"""Put the designed bars and hoops into the nonlinear frame sections, wall panels and coupling-beam hinges.

[REF NBC105-2025 §9.3.1.1 and Annex A §§4.1-4.3, 5.1-5.5, printed pp. 45, 60–70, 76–79]
[REF L031 Mander et al. (1988) DOI 10.1061/(ASCE)0733-9445(1988)114:8(1804) for the hoop-confined concrete]
[REF R01 PEER 2015/12 Appendix B.3 for the shape of the wall and bar curves]
[REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]

The strengths are the grades of the design (fck of the export, Fe500), so the model and the design describe the same
building. The curve shapes stay those of the PEER card. The steel comes from the calculated design file, which is not
a project drawing and is not approved.
"""
from __future__ import annotations

from functools import lru_cache
import json
import math
import os
from pathlib import Path

import numpy as np

from components.inputs.output_contract import atomic_json
from components.nbc105.reinforcement_design import nbc_failure
from components.nonlinear_time_history import wall_steel_plates

ENV_DESIGN = "OPENSEES_REINFORCEMENT_DESIGN"
ENV_CONFINE_ALL_ENDS = "OPENSEES_CONFINE_ALL_WALL_ENDS"     # "1" confines every pier end, also where the design needs no end zone
REPORT = "Designed_Reinforcement_In_Model.json"
FRAME_TAG_BASE = 300000          # sections 300000+, uniaxial materials 310000+, wall panels 330000+
MATERIAL_TAG_BASE = 310000
PANEL_TAG_BASE = 330000
# Fibre layers through the 40-50 mm cover. Two gave the response of eight. [REF docs/validation/20261223_NLTHA_SPEED/README.md]
COVER_LAYERS = 2
# (core fibres across the width, core fibres over the depth, side-cover layers) of a beam. A rigid floor holds both
# beam ends sideways, so only the division over the depth matters.
# [REF docs/validation/20261223_NLTHA_SPEED/README.md]
BEAM_FIBRES = (2, 24, 1)
STATUS = "CALCULATED_DESIGN_NOT_PROJECT_DRAWINGS_NOT_APPROVED"


def load_design(path, model_sha256):
    """Read a design that belongs to this exact model. [REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]"""
    design = json.loads(Path(path).read_bytes())
    if design.get("model_sha256") != model_sha256:
        raise ValueError("The reinforcement design belongs to another model. Run the design on this export again.")
    failed = {k: sum(map(nbc_failure, design[k])) if k in ("walls", "coupling_beams") and k in design else v["not_satisfied"]
              for k, v in design["summary"].items()}
    failed = {k: n for k, n in failed.items() if n}
    if failed:
        print("[REINFORCEMENT DESIGN] members that do not satisfy every NBC 105 rule:", json.dumps(failed), flush=True)
    return design


def beam_bars(width, depth, top, bottom, side, edge):
    """(y, z, area) of every bar in mm about the centroid; z points up. [REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]"""
    from components.nbc105.rc_section_design import Face, bar_area

    out = []
    for face, sign in ((Face(*top), 1), (Face(*bottom), -1)):
        half = width / 2 - edge - face.diameter / 2
        for y, _ in face.positions(edge):
            out += [(float(x), sign * (depth / 2 - y), bar_area(face.diameter))
                    for x in np.linspace(-half, half, face.count // face.layers)]
    rows, db = side
    half = width / 2 - edge - db / 2
    for z in np.linspace(-depth / 2, depth / 2, rows + 2)[1:-1]:
        out += [(s * half, float(z), bar_area(db)) for s in (-1, 1)]
    return out


def column_bars(size, per_side, diameter, edge, bundle=1, corner=0):
    """Bars on the perimeter of a square cage. A pair in contact is one fibre, and ``corner`` extra bars join the fibre of each corner. [REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]"""
    from components.nbc105.rc_section_design import bar_area

    line = [float(v) for v in np.linspace(-1, 1, per_side) * (size / 2 - edge - diameter / 2)]
    return [(y, z, (bundle + corner * (abs(y) == abs(z) == line[-1])) * bar_area(diameter))
            for y in line for z in line if abs(y) == line[-1] or abs(z) == line[-1]]


@lru_cache(None)
def confined_concrete(width, depth, cover, hoop, spacing, bar, across_width, across_depth, fco, eps_co, fyh, coefficient, *, cross_tie_mm=None):
    """Hoop-confined strength and strains; only bars held by a hoop leg count as restrained.

    [REF L031 Mander et al. (1988), doi:10.1061/(ASCE)0733-9445(1988)114:8(1804) Eqs. 5, 22-24 and 29, as in the existing column option]
    """
    from components.sections.column_confinement_option import ASSUMPTIONS
    from components.sections.mander_confinement import rectangular_confinement_from_detailing

    # Keep physical support positions for effectiveness. Only the transverse
    # area changes when the interior legs differ from the two outside legs.
    def effective_legs(lines):
        if cross_tie_mm is None:
            return lines
        if not (math.isfinite(cross_tie_mm) and 0 < cross_tie_mm <= hoop and lines > 2):
            raise ValueError("Interior ties require more than two lines and a positive diameter no larger than the hoop.")
        return 2 + (lines - 2) * (cross_tie_mm / hoop) ** 2

    result = rectangular_confinement_from_detailing(
        width_mm=width, depth_mm=depth, cover_mm=cover, hoop_diameter_mm=hoop, hoop_spacing_mm=spacing,
        longitudinal_bar_diameter_mm=bar, bars_along_width=across_width, bars_along_depth=across_depth,
        legs_x=effective_legs(across_depth), legs_y=effective_legs(across_width), fco_mpa=fco, fyh_mpa=fyh, eps_co=eps_co,
        hoop_ultimate_strain=ASSUMPTIONS["hoop_ultimate_strain"], ecu_coefficients=(coefficient,))
    return dict(fcc=result["fcc_mpa"], ecc=result["eps_cc"], ecu=result["eps_cu_by_coefficient"][str(coefficient)])


def beam_section(row, cover):
    """Arguments of ``DesignedModel.section`` for a designed beam. [REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]"""
    from components.nbc105.reinforcement_design import HOOP_ALLOWANCE

    hoops = row["hoops"]
    bars = beam_bars(row["width_mm"], row["depth_mm"], row["top"], row["bottom"], row["side"], cover + HOOP_ALLOWANCE)
    return ("BEAM", row["width_mm"], row["depth_mm"], row["fck_MPa"], bars, cover, hoops["hoop_mm"], hoops["spacing_mm"],
            min(row["top"][1], row["bottom"][1]), hoops["legs"], 2 + row["side"][0])


def column_section(row, cover):
    """Arguments of ``DesignedModel.section`` for a designed column. [REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]"""
    from components.nbc105.reinforcement_design import HOOP_ALLOWANCE

    hoops, size = row["hoops"], row["size_mm"]
    bars = column_bars(size, row["bars_per_side"], row["bar_mm"], cover + HOOP_ALLOWANCE, row.get("bundle", 1), row.get("corner_bars", 0))
    return ("COLUMN", size, size, row["fck_MPa"], bars, cover, hoops["hoop_mm"], hoops["spacing_mm"], row["bar_mm"], hoops["legs"], hoops["legs"])


def frame_core(section, fco, eps_co, fyh, coefficient, *, cross_tie_mm=None):
    """Confined concrete inside the hoops of a beam or column. [REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]"""
    _, width, depth, _, _, cover, hoop, spacing, tie_bar, across_width, across_depth = section
    return confined_concrete(width, depth, cover, hoop, spacing, tie_bar, across_width, across_depth, fco, eps_co, fyh, coefficient,
                             cross_tie_mm=cross_tie_mm)


def checked_concrete04(core, fco, eps, member):
    """Require a realizable compressive branch before any OpenSees call.

    [REF https://openseespydoc.readthedocs.io/en/latest/src/Concrete04.html]
    [REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]
    """
    strength, peak, cutoff = core["fcc"], core["ecc"], core["ecu"]
    if not all(math.isfinite(x) and x > 0 for x in (strength, peak, cutoff, fco, eps)):
        raise ValueError(f"{member}: invalid concrete properties. Expected finite positive magnitudes.")
    if cutoff <= peak:
        raise ValueError(f"{member}: Concrete04 crushing strain {cutoff:.8g} must exceed peak strain {peak:.8g}. "
                         "Review the actual hoop and cross-tie layout before running.")
    modulus = 2e3 * fco / eps
    if not math.isfinite(modulus) or modulus <= 1e3 * strength / peak:
        raise ValueError(f"{member}: Concrete04 initial tangent must exceed the peak secant.")
    return ["Concrete04", -strength * 1e3, -peak, -cutoff, modulus]


def wall_end_core(row, bar, hoops, fco, eps_co, fyh, coefficient, cover=40.):
    """Confined concrete inside the hoops of a pier end. [REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]"""
    across = [max(2, math.ceil((side - 2 * cover) / hoops["link_mm"]) + 1) for side in (row["thickness_mm"], row["end_zone_mm"])]
    return confined_concrete(row["thickness_mm"], row["end_zone_mm"], cover, hoops["hoop_mm"], hoops["spacing_mm"], bar, *across, fco, eps_co, fyh, coefficient)


def _frame_cores():
    """Translate the two driver switches. Legacy direct assembly omitted both.
    [REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]
    """
    from components.sections.column_confinement_option import (
        ENV_CORE_MODEL, ENV_MODE, MODE_CONSISTENT, MODE_UNCONFINED, MODE_UNCONFINED_CONSISTENT,
    )
    from components.nonlinear_time_history.research_building_materials import BEAM_CORE_ENV

    def enabled(key, default):
        if key not in os.environ:
            return default
        value = os.environ[key].strip().upper()
        if value in ("", MODE_UNCONFINED, MODE_UNCONFINED_CONSISTENT):
            return False
        if value == MODE_CONSISTENT:
            return True
        raise ValueError(f"Unsupported designed core switch {key}={value!r}")

    column = enabled(ENV_MODE, True)
    beam = enabled(BEAM_CORE_ENV, column)
    if beam and not column:
        raise ValueError("Confined beam cores need confined column cores.")
    law = "Concrete04" if column else "Concrete01"
    if ENV_MODE in os.environ and os.environ.get(ENV_CORE_MODEL, law).strip().lower() != law.lower():
        raise ValueError(f"Selected designed column core requires {law}.")
    return {"BEAM": beam, "COLUMN": column}


class DesignedModel:
    """Defines each distinct layout once and gives its tag to every member that uses it.

    [REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]
    """

    def __init__(self, ops, design, confine_all_ends=False):
        from components.nonlinear_time_history.material_source_sets import peer_single_source
        from components.nonlinear_time_history.wall_boundary_mapping import peer_boundary_materials
        from components.sections.column_confinement_option import resolve_ecu_coefficient

        self.ops, self.design, self.fy = ops, design, float(design["steel_fy_MPa"])
        self.confine_all_ends, self.added_ends = confine_all_ends, 0
        self.card, self.end_card = peer_single_source(), peer_boundary_materials()
        self.coefficient = resolve_ecu_coefficient()
        self.materials, self.sections, self.panels, self.rows = {}, {}, {}, []

    def _material(self, key, kind, *values):
        if key not in self.materials:
            self.materials[key] = MATERIAL_TAG_BASE + len(self.materials)
            self.ops.uniaxialMaterial(kind, self.materials[key], *values)
        return self.materials[key]

    @staticmethod
    @lru_cache(None)
    def _grade(fck):
        from components.sections.concrete_grade import grade_properties

        return grade_properties(f"M{fck:g}")

    def bar_law(self):
        """OpenSees name and values of the bar material. [REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]"""
        f = self.card["frame_section"]
        return ["Steel02", self.fy * 1e3, f["E0_mpa"] * 1e3, f["steel_b"], f["steel_R0"], f["steel_cR1"], f["steel_cR2"]]

    def _bar(self):
        return self._material("bar", *self.bar_law())

    # --- frames ---

    def section(self, kind, width, depth, fck, bars, cover, hoop, spacing, tie_bar, across_width, across_depth, torsion_factor=1., confined=True, *, cross_tie_mm=None):
        """Fibre section with cover, hoop-confined core and every bar. ``confined=False`` gives the core the plain concrete of the cover, for comparison only.

        [REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]
        """
        from components.sections.definitions import RC_SECTION_CONFIG, rectangular_torsion_J

        key = (kind, width, depth, fck, tuple(bars), cover, hoop, spacing, tie_bar, across_width, across_depth, torsion_factor, confined, cross_tie_mm)
        if key in self.sections:
            return self.sections[key]
        grade, ops = self._grade(fck), self.ops
        fco, eps = grade["fc_cylinder_mpa"], abs(grade["eps_c0"])
        frame = self.card["frame_section"]
        core = (frame_core((kind, width, depth, fck, bars, cover, hoop, spacing, tie_bar, across_width, across_depth),
                           fco, eps, self.fy, self.coefficient, cross_tie_mm=cross_tie_mm) if confined
                else dict(fcc=fco, ecc=eps, ecu=abs(frame["cover_epsU"])))
        cover_law = ["Concrete01", -fco * 1e3, -eps, 0., frame["cover_epsU"]]
        core_law = (checked_concrete04(core, fco, eps, f"{kind} {width:g} x {depth:g} mm, ties at {spacing:g} mm")
                    if confined else cover_law)
        cover_tag = self._material(("cover", fck), *cover_law)
        core_tag = self._material(("core", *core_law), *core_law) if confined else cover_tag
        bar_tag = self._bar()
        tag = self.sections[key] = FRAME_TAG_BASE + len(self.sections)
        template = next(v for k, v in RC_SECTION_CONFIG.items() if ("BEAM" in k) == (kind == "BEAM"))
        n, m = int(template["core_fibers"]), COVER_LAYERS
        across, over, side = BEAM_FIBRES if kind == "BEAM" else (n, n, m)
        cover_over = over if kind == "BEAM" else 2 * n
        nu = float(template.get("poisson_ratio", .2))
        torsion = grade["Ec_mpa"] / (2 * (1 + nu)) * rectangular_torsion_J(width, depth) * 1e-9 * torsion_factor
        h, b = width / 2e3, depth / 2e3
        inset = (cover + hoop / 2) / 1e3
        cy, cz = h - inset, b - inset
        ops.section("Fiber", tag, "-GJ", torsion)
        ops.patch("rect", core_tag, across, over, -cy, -cz, cy, cz)
        for ny, nz, *corners in ((side, cover_over, -h, -b, -cy, b), (side, cover_over, cy, -b, h, b),
                                 (across, m, -cy, -b, cy, -cz), (across, m, -cy, cz, cy, b)):
            ops.patch("rect", cover_tag, ny, nz, *corners)
        for y, z, area in bars:
            ops.fiber(y / 1e3, z / 1e3, area * 1e-6, bar_tag)
        self.rows.append(dict(section_tag=tag, kind=kind, width_mm=width, depth_mm=depth, fck_MPa=fck, bars=len(bars),
                              core_fibres=across * over, cover_layers=m,
                              steel_ratio=sum(a for *_, a in bars) / (width * depth), hoop_mm=hoop, spacing_mm=spacing, torsion_factor=torsion_factor,
                              fco_MPa=fco, fcc_MPa=core["fcc"], eps_cc=core["ecc"], eps_cu=core["ecu"],
                              eps_cr=grade["et"], eps_c0=eps, eps_cover_lost=abs(frame["cover_epsU"]),
                              cover_material_tag=cover_tag, core_material_tag=core_tag,
                              core_confined=confined, cover_law=cover_law, core_law=core_law,
                              # Outermost fibre of each material, measured from the section centre
                              fibre_points_m=dict(COVER=[h - inset / side / 2, b - b / cover_over], CORE=[cy - cy / across, cz - cz / over],
                                                  STEEL=[max(v[0] for v in bars) / 1e3, max(v[1] for v in bars) / 1e3])))
        if cross_tie_mm is not None:
            self.rows[-1]["cross_tie_mm"] = cross_tie_mm
        return tag

    def frames(self, payload, torsion=None):
        """Section tag of every designed beam segment and column, by position in the export's frame list.

        ``torsion`` holds the share of the uncracked torsional stiffness of a beam object. [REF NBC105-2025 §3.4, printed p. 19]
        """
        self.frame_cores = _frame_cores()
        cover, out = self.design["cover_mm"], {}
        for row in self.design["beams"]:
            section = beam_section(row, cover["BEAM"])
            for i in row["segments"]:
                out[i] = self.section(*section, (torsion or {}).get(str(payload["frames"][i].get("object")), 1.),
                                      confined=self.frame_cores["BEAM"], cross_tie_mm=row["hoops"].get("cross_tie_mm"))
        for row in self.design["columns"]:
            out[row["segment"]] = self.section(*column_section(row, cover["COLUMN"]),
                                               confined=self.frame_cores["COLUMN"], cross_tie_mm=row["hoops"].get("cross_tie_mm"))
        wanted = {i for i, f in enumerate(payload["frames"]) if f["category"] in ("BEAM", "COLUMN")}
        if set(out) != wanted:
            raise ValueError(f"The reinforcement design covers {len(out)} of {len(wanted)} beam and column elements.")
        return out

    # --- walls ---

    def _steel(self, region):
        s = self.card["wall_steel"] if region == "WEB" else self.end_card["steel_vertical"]
        return self._material(("wall steel", region), "SteelMPF", self.fy * 1e3, self.fy * 1e3, s["E0"] * 1e3, s["bp"], s["bn"],
                              *(s[k] for k in ("R0", "cR1", "cR2", "a1", "a2", "a3", "a4")))

    def _concrete(self, fck, confined=None):
        from components.sections.concrete_grade import apply_to_wall_concrete
        from components.validation.parameter_studies import CM

        c = apply_to_wall_concrete(self.card["wall_concrete"], self._grade(fck))
        if confined:
            # Chang and Mander (1994) shape term r = f'c/5.2 - 1.9; it gives the 12.07 printed on the PEER confined card.
            c.update(fpcc=-confined["fcc"], epcc=-confined["ecc"], rc=confined["fcc"] / 5.2 - 1.9, xcrn=self.end_card["concrete"]["xcrn"])
        return self._material(("wall concrete", *(c[k] for k in CM)), "ConcreteCM", *(c[k] * (1e3 if k in ("fpcc", "Ec", "ft") else 1.) for k in CM),
                              *(("-GapClose", 0) if confined else ()))

    def _limits(self, fck):
        """Strain limits of the plain concrete of a wall web, with the same strain at loss as the cover of beams and columns."""
        grade = self._grade(fck)
        return dict(eps_cr=grade["et"], eps_c0=abs(grade["eps_c0"]), eps_cover_lost=abs(self.card["frame_section"]["cover_epsU"]))

    def _panel(self, region, concrete, horizontal, vertical, note):
        key = (region, concrete, round(horizontal, 7), round(vertical, 7))
        if key not in self.panels:
            tag = self.panels[key] = PANEL_TAG_BASE + len(self.panels)
            fsam = self.card["fsam"]
            self.ops.nDMaterial("FSAM", tag, 0., self._steel("WEB"), self._steel(region), concrete, horizontal, vertical, fsam["nu"], fsam["alpha"])
            self.rows.append(dict(panel_tag=tag, kind="WALL_" + region, horizontal_ratio=horizontal, vertical_ratio=vertical, **note))
        return self.panels[key]

    def walls(self, payload, model_sha256):
        """(web tag, end-zone tag) of every pier shell, by position in the export's shell list."""
        from components.nbc105.reinforcement_design import end_zone_hoops
        from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout

        rows, out = {r["pier"]: r for r in self.design["walls"]}, {}
        piers = node_derived_pier_layout(payload, model_sha256)["piers"]
        self.plates = wall_steel_plates.thicknesses(self.design["walls"], {p["id"]: p["source_shell_indices"] for p in piers})
        for pier in piers:
            row = rows.pop(pier["id"])
            if row.get("plate_mm") and not row.get("net_mm"):
                raise ValueError("This design counts concrete where the wall plates are. Make the design again.")
            fck, ratios = row["fck_MPa"], [row["horizontal_ratio"], row["web_ratio"], row["end_ratio"] if row["end_bars"] else row["web_ratio"]]
            level, middle, edge = wall_steel_plates.concrete_only(row["thickness_mm"], row.get("plate_mm"), *ratios)[1:]    # the bars keep their area
            web = self._panel("WEB", self._concrete(fck), level, middle, self._limits(fck))
            end, bar, hoops = web, row["end_bars"][1] if row["end_bars"] else None, row["end_hoops"]
            if bar is None and self.confine_all_ends:
                # The web bars run through the end. Only hoops are added, by the rule for a required end zone.
                bar, self.added_ends = row["web_bars"][0], self.added_ends + 1
                hoops = end_zone_hoops(row["end_zone_mm"], row["thickness_mm"], bar, fck)
            if bar is not None:
                if not hoops:
                    raise ValueError(f"No hoop confines the ends of pier {pier['id']}.")
                grade = self._grade(fck)
                core = wall_end_core(row, bar, hoops, grade["fc_cylinder_mpa"], abs(grade["eps_c0"]), self.fy, self.coefficient)
                end = self._panel("END_ZONE", self._concrete(fck, core), level, edge,
                                  dict(fcc_MPa=core["fcc"], eps_cc=core["ecc"], eps_cu=core["ecu"], eps_cr=self._limits(fck)["eps_cr"]))
            out.update((i, (web, end)) for i in pier["source_shell_indices"])
        if rows:
            raise ValueError(f"{len(rows)} designed wall piers are not in this model.")
        return out


def save_wall_edges(folder, edges):
    """Add the panel tags of the first and last strip of every wall element, by shell index, to the in-model report.

    [REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]
    """
    path = Path(folder) / REPORT
    atomic_json(path, dict(json.loads(path.read_text(encoding="utf-8")), wall_edge_panels_by_shell={str(k): v for k, v in edges.items()}))


def section_notes(design_file, templates):
    """What the notes of a run say about its concrete sections. A run with a design never lists the old templates as its members.

    [REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]
    """
    if not design_file:
        return dict(RC_template_inputs=templates)
    return dict(frame_materials=f"Beams, columns and walls have the sizes, bars and hoops of the reinforcement design. Their strengths and strains are in {REPORT}",
                RC_template_inputs="NOT USED in this run. The members come from the reinforcement design. Only the fibre count and Poisson ratio of the old templates are read")


def install(ops, payload, folder, model_sha256, torsion=None):
    """Define the designed sections when a design is selected. Returns None otherwise.

    [REF docs/source/components/nonlinear_time_history/designed_reinforcement.py.md]
    """
    path = os.environ.get(ENV_DESIGN, "").strip()
    if not path:
        return None
    from components.shared.file_hashing import sha256_file

    model = DesignedModel(ops, load_design(path, model_sha256), os.environ.get(ENV_CONFINE_ALL_ENDS) == "1")
    frames, walls = model.frames(payload, torsion), model.walls(payload, model_sha256)
    summary = dict(status=STATUS, frame_cores_confined=model.frame_cores, design_sha256=sha256_file(path), frame_elements=len(frames), frame_sections=len(model.sections),
                   wall_shells=len(walls), wall_panels=len(model.panels), beams_with_cracked_torsion=len(torsion or {}),
                   pier_ends_confined_beyond_the_design=model.added_ends, steel_fy_MPa=model.fy,
                   steel_E_MPa=model.card["frame_section"]["E0_mpa"], bar_material_tag=model._bar(), wall_shells_with_steel_plate=len(model.plates))
    atomic_json(Path(folder) / REPORT, dict(summary, curve_shapes="PEER 2015/12 Appendix B.3", confinement="Mander et al. (1988) for confined cores. Unconfined cores use the cover law.",
                                            steel_law=model.bar_law(),
                                            layouts=model.rows, frame_section={str(k): v for k, v in frames.items()},
                                            wall_panels_by_shell={str(k): v for k, v in walls.items()},
                                            wall_plate_m_by_shell={str(k): v for k, v in model.plates.items()}))
    print("[DESIGNED REINFORCEMENT]", json.dumps(summary), flush=True)
    return dict(frames=frames, walls=walls, plates=model.plates, save_edges=lambda edges: save_wall_edges(folder, edges))


def coupling_beam_demand(design, payload, demand):
    """Coupling-beam demand file whose shears give the strength of the designed diagonal bars.

    The hinge builder sets Vn = V / 0.87, so V = 1.74 Asd fy sin(alpha) gives Vn = 2 Asd fy sin(alpha).
    [REF NBC105-2025 Annex A Eq. 5.5.2(b), printed p.79]
    """
    from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout

    strength = {r["beam"]: r["design_strength_kN"] for r in design["coupling_beams"]}
    objects = {str(payload["shells"][o["header_shell_indices"][0]]["object"]): strength[o["id"]]
               for o in node_derived_pier_layout(payload, design["model_sha256"])["openings"]}
    rows = [dict(row, vu_kN=objects[str(row["object"])], elastic_vu_kN=row["vu_kN"]) for row in demand["lintels"]]
    return dict(demand, lintels=rows, source="Strength of the designed diagonal bars, NBC 105:2025 Annex A Eq. 5.5.2(b)")
