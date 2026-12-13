"""One physical support-case contract shared by ESM, Rayleigh, modal, MRSM, LTHA and NLTHA.

[REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]
[REF components/model/assembly.py build_complete_model]

32 exact foundation joints are USER-CONFIRMED. The other 44 exported
source-restraint IDs are SHEAR-WALL MESH POINTS, not independent foundations.
Changing fixities here does not reconstruct missing ETABS auto-edge/MPC
constraints or prove the solver's native equivalence.
"""
from __future__ import annotations

# User-confirmed 32 OpenSees support tags for the present November 2026
# 25-storey project ONLY. Do not silently substitute for other EDB exports.
PROJECT_PRIMARY_32 = (
    76,1,2,75,72,4,5,73,71,3,74,6,7,14,63,70,
    35,42,25,26,51,52,23,24,53,54,8,64,13,69,36,41
)
assert len(PROJECT_PRIMARY_32)==len(set(PROJECT_PRIMARY_32))==32

DEFAULT_SUPPORT_CASE = "PHYSICAL_32"
CHOICES = ("PHYSICAL_32", "SOURCE_76", "WALL_BASE_97")
UI_CHOICES = (
    ("32 physical foundation supports (primary)", "PHYSICAL_32"),
    ("76 source restraint points (diagnostic)", "SOURCE_76"),
    ("97 idealized wall-base restraints (diagnostic)", "WALL_BASE_97"),
)
_ALIASES = {
    "32": "PHYSICAL_32", "PHYSICAL_32": "PHYSICAL_32",
    "76": "SOURCE_76", "SOURCE_76": "SOURCE_76",
    "97": "WALL_BASE_97", "WALL_BASE_97": "WALL_BASE_97",
}


def normalize_support_case(value):
    """Normalize only explicit, enumerated support scenarios.

    [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md §A]
    """
    key=DEFAULT_SUPPORT_CASE if value is None else str(value).strip().upper()
    if key not in _ALIASES:
        raise ValueError("Unknown support case "+str(value)+"; choose 32, 76 or 97")
    return _ALIASES[key]


def _positive_support_tag(value):
    if isinstance(value, bool):
        raise ValueError("Boolean solver support tag invalid")
    if isinstance(value, int):
        tag=value
    elif isinstance(value, str) and value.isdecimal():
        tag=int(value)
    else:
        raise ValueError("Invalid solver support tag: "+repr(value))
    if tag<=0:
        raise ValueError("Invalid nonpositive solver support tag")
    return tag


def _unique_support_tags(raw):
    if not isinstance(raw,(list,tuple)) or not raw:
        raise ValueError("Actual solver support tag list missing")
    tags=[_positive_support_tag(value) for value in raw]
    if len(set(tags))!=len(tags):
        raise ValueError("Duplicate actual solver support tag")
    return tags


def _source_restraint_map(raw):
    if not isinstance(raw,dict):
        raise ValueError("Source exported restraint mapping is required")
    result={}
    for value,flags in raw.items():
        tag=str(_positive_support_tag(value))
        if tag in result:
            raise ValueError("Duplicate normalized source restraint tag "+tag)
        if (not isinstance(flags,(list,tuple)) or len(flags)!=6
                or any(type(v) not in (int,bool) or v not in (0,1) for v in flags)):
            raise ValueError("Invalid six-DOF source restraint at tag "+tag)
        result[tag]=list(flags)
    return result


def select_support_case(data, topology, case=None, *, wall_base_extension=None):
    """Return reviewed support case without modifying the exported model.

    [REF components/model/assembly.py _gravity_wall_support_strategy]
    Physical 32 is project-specific: missing tags or invalid restraints
    block this choice rather than inventing fixed DOFs. The diagnostic
    97 case requires the existing geometry-driven wall-edge extension.
    """
    profile=normalize_support_case(case)
    if not isinstance(data,dict) or not isinstance(data.get("supports"),dict):
        raise ValueError("Source exported restraint mapping is required")
    original=_source_restraint_map(data["supports"])
    primary={str(n) for n in PROJECT_PRIMARY_32}
    if len(primary)!=32:
        raise RuntimeError("Invalid 32 physical foundation tag contract")
    missing=sorted(primary-original.keys(), key=int)
    if missing:
        raise ValueError("Missing user-confirmed 32 physical foundation tags: "+",".join(missing))
    selected={}; added=[]
    if profile=="PHYSICAL_32":
        for tag in sorted(primary,key=int):
            if not original[tag][2]:
                raise ValueError("User-confirmed physical support has no native vertical restraint: "+tag)
            selected[tag]=original[tag]
        purpose="PRIMARY_32_PHYSICAL_FOUNDATIONS_NATIVE_EDGE_TRANSFER_UNVERIFIED"
    elif profile=="SOURCE_76":
        if len(original)!=76:
            raise ValueError("76 source diagnostic requires exactly 76 original restrained tags")
        selected=original
        purpose="DIAGNOSTIC_76_SOURCE_RESTRAINTS_NOT_76_PHYSICAL_FOUNDATIONS"
    else:
        if len(original)!=76 or wall_base_extension is None:
            raise ValueError("97 diagnostic requires 76 source tags, native wall topology and explicit wall-base extension")
        selected,added=wall_base_extension(
            data,topology,"CONTINUOUS_WALL_BASE_FIXED")
        selected=_source_restraint_map(selected)
        added=_unique_support_tags(added)
        if len(selected)!=97 or len(added)!=21:
            raise ValueError("97 extension must create exactly 21 geometric wall-base restraint points")
        if any(selected.get(tag)!=flags for tag,flags in original.items()):
            raise ValueError("97 diagnostic extension changed original source restraints")
        if set(selected)-set(original)!={str(tag) for tag in added}:
            raise ValueError("97 diagnostic extension added-node identities do not match")
        if any(selected[str(tag)]!=[1]*6 for tag in added):
            raise ValueError("97 diagnostic added points must have six fixed DOFs")
        added=sorted(added)
        purpose="DIAGNOSTIC_97_ADDED_FIXED_WALL_BASE_IDEALIZATION"
    excluded=sorted(set(original)-set(selected),key=int)
    return dict(
        profile=profile, supports=selected, added_wall_mesh_support_tags=added,
        excluded_mesh_point_tags=[int(t) for t in excluded],
        source_restraint_count=len(original),
        user_confirmed_physical_foundation_count=32,
        selected_restraint_count=len(selected),
        engineering_acceptance="NOT_VERIFIED",
        native_wall_edge_mpc_transfer="NOT_VERIFIED",
        purpose=purpose,
    )


def require_runtime_support_case(case, report):
    """Reject stale exported runtime that ignored the selected foundation case.

    [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]
    [REF components/model/assembly.py MODEL_REPORT support_case_evidence]
    This checks executed OpenSees source support identities, not native ETABS
    wall auto-edge/MPC equivalence. Never silently accept an old 76-restraint
    bundle after the user selected 32 real foundations.
    """
    profile=normalize_support_case(case)
    if not isinstance(report,dict):
        raise ValueError("Model runtime report unavailable; refresh exported OpenSees_Runtime_V118")
    actual=set(_unique_support_tags(report.get("gravity_base_support_tags")))
    details=report.get("support_case_evidence") or {}
    if not isinstance(details,dict):
        raise ValueError("Invalid runtime support case evidence")
    expected=32 if profile=="PHYSICAL_32" else 76 if profile=="SOURCE_76" else 97
    if not actual or len(actual)!=expected or details.get("profile")!=profile:
        raise ValueError(
            "Selected physical support case "+profile+" not applied by model runtime; "
            "refresh/rebuild the exported OpenSees_Runtime_V118 from current source. "
            "Actual restraints="+str(len(actual))+
            " source profile="+str(details.get("profile","UNAVAILABLE")))
    if profile=="PHYSICAL_32" and actual!={int(x) for x in PROJECT_PRIMARY_32}:
        raise ValueError("Physical 32 support tags differ from this current model source")
    return dict(status="MATCHED_SELECTED_CASE_NOT_NATIVE_EQUIVALENT",
                selected_profile=profile,actual_supports=len(actual),
                native_wall_edge_mpc_equivalence="NOT_VERIFIED")

def solver_reaction_support_tags(report, support_case=DEFAULT_SUPPORT_CASE):
    """[REF docs/source/components/model/support_case_contract.py.md]
    Recover reaction recorder nodes from ACTUAL assembled OpenSees supports.

    A source export can contain 76 mixed foundation/wall-mesh restraint IDs
    even when the model builder selected 32 physical foundation supports.
    This identifies runtime nodes only; edge/MPC transfer and ETABS numeric
    reaction equivalence remain explicitly NOT_VERIFIED.
    """
    if not isinstance(report, dict):
        raise ValueError("Actual solver model-build report is required")
    tags = _unique_support_tags(report.get("gravity_base_support_tags"))
    profile = normalize_support_case(support_case)
    require_runtime_support_case(profile, report)
    return sorted(tags)
