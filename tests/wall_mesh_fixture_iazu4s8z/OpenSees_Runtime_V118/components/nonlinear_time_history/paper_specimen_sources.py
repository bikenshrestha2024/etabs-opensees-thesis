"""Paper specimen reference-data validation; does not overwrite building RC design.

Source: Kolozvari, Orakcal & Wallace, PEER 2015/12 Sections 3.2.1–3.2.2.
RW2 = Thomsen and Wallace (1995), RW-A15-P10-S78 = Tran and Wallace (2012).
[REF R01 PEER 2015/12 Sections 3.2.1-3.2.2 and Appendix B.3 (specimens RW2 and RW-A15-P10-S78)]
"""
import json
import math
from pathlib import Path

INCH_TO_M=0.0254
KSI_TO_MPA=6.894757293168361

def validate_specimen_register(path):
    """[REF R01 PEER 2015/12 Sections 3.2.1-3.2.2]"""
    payload=json.loads(Path(path).read_text(encoding="utf-8"))
    if not payload.get("source",{}).get("report","").startswith("Kolozvari"):
        raise ValueError("Wrong experiment-source register")
    specimens=payload.get("specimens")
    if not isinstance(specimens,list) or not specimens:
        raise ValueError("Missing specimens")
    names=set()
    for sp in specimens:
        name=str(sp.get("specimen_id",""))
        if name in names or not name:
            raise ValueError("Duplicate/empty specimen")
        names.add(name)
        if sp.get("project_transfer_approved") is not False:
            raise ValueError("Published specimen is not a project-approved section")
        for k in ("width_in","thickness_in","height_in"):
            v=float(sp[k])
            if not math.isfinite(v) or v<=0:
                raise ValueError(f"{name}: invalid {k}")
        sp["geometry_m"]={k.removesuffix("_in")+"_m":float(sp[k])*INCH_TO_M
                          for k in ("width_in","thickness_in","height_in")}
    return payload

def specimen_benchmark_only(specimen):
    """Generate benchmark labels without modifying any project fiber sections. [REF R01 PEER 2015/12 Sections 3.2.1-3.2.2]"""
    if specimen.get("project_transfer_approved") is not False:
        raise ValueError("Cannot silently approve specimen parameters for building")
    return {"specimen_id":specimen["specimen_id"],
            "source_locator":specimen["source_locator"],
            "reinforcement_note":specimen["boundary_reinforcement"],
            "project_section_overwrite_allowed":False,
            "numerical_validation":"NOT_RUN"}


def appendix_b3_material_inputs(path):
    """Load EXACT PEER B.3 benchmark values and convert ksi→kN/m² once.

    These remain test specimen cards. They cannot update building fiber
    materials unless an independent approved project calibration exists.
    [REF R01 PEER 2015/12 Appendix B.3]
    """
    import math
    data=json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("specimen")!="RW-A15-P10-S78" or data.get("units")!="kip-in-sec-ksi":
        raise ValueError("Wrong PEER B.3 benchmark specimen/units")
    if data.get("building_rebar_approved") is not False or data.get("building_confinement_approved") is not False:
        raise ValueError("PEER specimen data must not assert project approval")
    wall=data["wall"]
    widths=wall["fibers_width_in"]
    if len(widths)!=5 or sum(widths)!=wall["width_in"] or (
        wall.get("fiber_regions")!=["boundary","web","web","web","boundary"]):
        raise ValueError("B.3 confined boundary fiber arrangement was changed")
    if len(wall["vertical_node_elevations_in"])!=6:
        raise ValueError("B.3 requires five wall elements")
    for name,card in data["concrete_cm"].items():
        if card["fpcc_ksi"]>=0 or card["epcc"]>=0:
            raise ValueError("ConcreteCM compression must be negative")
        for k in ("fpcc_ksi","Ec_ksi","ft_ksi"):
            if not math.isfinite(float(card[k])):
                raise ValueError("Nonfinite concrete parameter")
    converted={}
    ksi_to_kN_m2=KSI_TO_MPA*1000.0
    for region,parameters in data["concrete_cm"].items():
        values=dict(parameters)
        for key in ("fpcc_ksi","Ec_ksi","ft_ksi"):
            values[key.replace("_ksi","_kN_m2")]=values.pop(key)*ksi_to_kN_m2
        converted[region]=values
    return dict(
        status="PAPER_B3_EXACT_VALUES_ONLY_NOT_PROJECT_VERIFIED",
        specimen=data["specimen"],
        boundary_vs_web_concrete=converted,
        fsam=data["fsam"],
        steel_mpf=data["steel_mpf"],
        source=data["source"],
        apply_to_building_allowed=False)
