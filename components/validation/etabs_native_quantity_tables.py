"""Read native ETABS quantity tables without altering source structural inputs.

The table names and column keys differ among ETABS versions. Capture exact
native rows, preserve unknown units/fields and refuse inferred equivalence.
Use from existing gravity_etabs_direct.connect_and_compare only.
"""
from __future__ import annotations
import csv
import hashlib
import io
import json
from pathlib import Path

KEYWORDS=("material list","material quantities","material quantity",
          "concrete quantities","weight and mass","section properties",
          "area object","frame object","load pattern","load assignments",
          "end length offset","end len offset","insertion point",
          "section property assignment","frame assignment","area assignment",
          "shell uniform load set","uniform load set","floor object",
          "wall object","beam object","column object","brace object",
          "self weight option","self weight multiplier","slab property",
          "wall property","section property definitions",
          "load case","case definitions","nonlinear static",
          "p-delta","pdelta","story shears","story drifts",
          "story displacements","joint displacements",
          "diaphragm displacements","base reactions",
          "story forces","diaphragm center","modal participating mass")


# Catalog families are discovery hints, not proof of table semantics.
# Do not substitute object connectivity for native analytical connectivity.
EVIDENCE_FAMILIES={
    "beam_end_offsets":("end length offset","end len offset","material list","self weight option"),
    "wall_stiffness":("area property modifiers","area assign","shell assign","wall property","area section property"),
    "analytical_mesh":("element connectivity","objects and elements","analysis model","analytical model","analysis element","auto mesh","automesh"),
    "mesh_edge_constraints":("edge constraint","joint constraint","point constraint","constraint definition","constraint assignment","constraint force","joint assign"),
    "physical_supports":("joint reaction","joint restraint","point restraint","base reaction"),
    "rigid_end_zones":("end length offset","end len offset","insertion point","frame release","frame assign"),
    "outrigger_belt_transfer":("element joint force","element forces","frame forces","pier forces","spandrel forces","group assign","group definition"),
    "foundation_section_cuts":("section cut","sectioncut","element joint force","joint reaction"),
}


def evidence_families(table):
    """[REF docs/source/components/validation/etabs_native_quantity_tables.py.md]

    Match native catalog names/keys, allowing CSI naming variations."""
    name=(table["name"]+" "+table["key"]).casefold().replace("-"," ").replace("_"," ")
    name=" ".join(name.split())
    return [family for family,terms in EVIDENCE_FAMILIES.items()
            if any(term in name for term in terms)]


def _tuple_success(raw, minimum, label):
    """Check a CSI COM return tuple and return it unchanged.

    Args:
        raw: Value returned by the ETABS API call.
        minimum: Minimum accepted tuple length.
        label: Call description used in the error text.
    Returns:
        ``raw`` when it is a tuple or list of at least ``minimum`` items whose last item is the
        return code 0 or None.
    Raises:
        RuntimeError: when the contract or the return code is violated.
    """
    if not isinstance(raw,(tuple,list)) or len(raw)<minimum or raw[-1] not in (0,None):
        raise RuntimeError(f"{label}: unexpected CSI return contract/status {repr(raw)[:250]}")
    return raw


def _table_catalog(sap):
    """Return the catalog of native ETABS database tables.

    Args:
        sap: ETABS ``SapModel`` object.
    Returns:
        List of ``{"key", "name"}`` dicts in catalog order.
    Raises:
        RuntimeError: on an unexpected COM return contract.
        ValueError: when the key or name list length differs from the reported count.
    """
    raw=_tuple_success(sap.DatabaseTables.GetAvailableTables(),4,"GetAvailableTables")
    # CSI API contract: NumberTables, TableKey[], TableName[], ImportType[], ret.
    n=int(raw[0])
    keys=list(raw[1])
    names=list(raw[2])
    if n<0 or len(keys)!=n or len(names)!=n:
        raise ValueError("ETABS native table catalog length mismatch")
    return [{"key":str(keys[i]),"name":str(names[i])} for i in range(n)]


def _get_native_table(sap,key):
    """Normalize CSI comtypes' actual OUT-parameter tuple, as seen in ETABS v23.

    Signature INPUTS: TableKey, FieldKeyList, GroupName, TableVersion,
                      FieldsKeysIncluded, NumberRecords, TableData.
    Actual comtypes RETURNS on this installation:
        (FieldKeyList_or_GroupName, TableVersion,
         FieldsKeysIncluded, NumberRecords, TableData, retcode)
    This is SIX items, not the eight synthetic inputs+outputs assumed by V01.
    Never index result[4] for field names: result[4] is flattened data.
    """
    raw=sap.DatabaseTables.GetTableForDisplayArray(
        str(key),[],"",0,[],0,[])
    if not isinstance(raw,(list,tuple)):
        raise RuntimeError("GetTableForDisplayArray "+str(key)+
                           ": CSI returned non-tuple "+repr(type(raw)))
    if len(raw)==6:
        # Verified directly against user ETABS v23 log 2026-11-09 22:10:47.
        version,header,number,data,code=raw[1],raw[2],raw[3],raw[4],raw[5]
    elif len(raw)==8:
        # Some wrappers retain supplied arguments in the output tuple.
        version,header,number,data,code=raw[3],raw[4],raw[5],raw[6],raw[7]
    else:
        raise RuntimeError("GetTableForDisplayArray "+str(key)+
                           ": unsupported tuple length "+str(len(raw))+
                           " (expected six or eight)")
    if code not in (0,None):
        raise RuntimeError("GetTableForDisplayArray "+str(key)+
                           ": CSI retcode="+repr(code))
    try:
        fields=[str(x) for x in header]
        count=int(number)
        flat=list(data)
    except (TypeError,ValueError) as exc:
        raise ValueError("Invalid CSI fields/count/data for "+str(key)) from exc
    if count<0 or (not fields and count):
        raise ValueError("Invalid ETABS table header for "+str(key))
    if len(flat)!=count*len(fields):
        raise ValueError("Native ETABS table flattened length mismatch: "+
                         str(key)+" | nrows="+str(count)+
                         " | ncols="+str(len(fields))+
                         " | flat="+str(len(flat)))
    return fields,[flat[i*len(fields):(i+1)*len(fields)] for i in range(count)]


# Roles describe the native table. A populated detail table still needs review
# against member IDs, bar placement, confinement, and the adopted material law.
_RC_TABLE_ROLES = {
    "SOURCE_GEOMETRY": (
        "area assignments - pier labels", "area assignments - spandrel labels",
        "area assignments - section properties", "pier section properties",
        "spandrel section properties", "wall property definitions - specified",
        "area section property definitions - summary",
    ),
    "DESIGN_INPUT": (
        "shear wall design preferences - ", "shear wall pier design overwrites - ",
        "shear wall spandrel design overwrites - ",
        "frame section property definitions - concrete beam reinforcing",
    ),
    "DESIGN_DEMAND": (
        "shear wall pier design summary - ", "shear wall spandrel design summary - ",
        "concrete beam design summary - ",
    ),
    "DETAIL_FOR_REVIEW": (
        "area assignments - wall hinge reinforcement",
        "section designer shapes - reinforcing",
    ),
    "MATERIAL_CATALOG": (
        "material properties - concrete data", "material properties - rebar data",
        "reinforcing bar sizes",
    ),
}


def _rc_table_role(key):
    name = key.casefold()
    for role, prefixes in _RC_TABLE_ROLES.items():
        if name.startswith(prefixes):
            return role
    return None


def extract_rc_reinforcement_evidence(sap, *, source_edb_sha256):
    """Capture native wall and coupling evidence without approving any schedule.

    [REF docs/source/components/validation/etabs_native_quantity_tables.py.md]
    """
    available = _table_catalog(sap)
    visible_keys = {table["key"] for table in available}
    catalog = {table["key"]: (table["name"], None) for table in available}
    notes = []
    try:
        raw = _tuple_success(sap.DatabaseTables.GetAllTables(), 6, "GetAllTables")
        expected = int(raw[0])
        if any(len(column) != expected for column in raw[1:5]):
            raise ValueError("GetAllTables returned inconsistent column lengths")
        for key, name, _, empty in zip(*raw[1:5]):
            catalog[str(key)] = (str(name), bool(empty))
    except Exception as exc:
        notes.append(f"Full ETABS catalog unavailable: {exc}")

    tables = []
    for key, (name, empty) in catalog.items():
        role = _rc_table_role(key)
        if role is None:
            continue
        table = {"key": key, "name": name, "role": role}
        if key not in visible_keys:
            table["status"] = "EMPTY" if empty else "NOT_AVAILABLE"
        else:
            try:
                fields, records = _get_native_table(sap, key)
                table.update(fields=fields, records=records, status="READ" if records else "EMPTY")
            except Exception as exc:
                table.update(status="READ_FAILED", error=str(exc))
        tables.append(table)

    return {
        "source_edb_sha256": source_edb_sha256,
        "etabs_present_units": int(sap.GetPresentUnits()),
        "calibration_status": "REQUIRES_REVIEWED_PROJECT_DETAILING",
        "catalog_notes": notes,
        "tables": tables,
    }


def export_native_quantity_tables(sap,output_dir,*,log=None,gravity_combo=None,
                                  private_gravity_case_names=None):
    """[REF docs/source/components/validation/etabs_native_quantity_tables.py.md]

    Pin and restore native database display selection when requested.

    The existing EQ/PDelta adapter owns CSI selection snapshot/restore.
    If the API does not expose the combo selection, do not pretend a
    case-scoped extraction was performed.
    Only a disposable working copy may initialize selection without
    snapshotting. Its raw tables include both verified constituent cases.
    """
    if gravity_combo is None:
        return _export_tables(sap,output_dir,log=log,selection=None)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    mesh = _export_analytical_mesh(sap, out, log=log)
    try:
        manifest = _export_gravity_tables(
            sap, out, gravity_combo, mesh, log=log,
            private_gravity_case_names=private_gravity_case_names)
    except Exception as exc:
        error = type(exc).__name__ + ": " + str(exc)
        manifest = _quantity_manifest([], [], analytical_mesh=mesh, table_error=error)
        _write_quantity_manifest(out, manifest)
        if log:
            log("ETABS_NATIVE_QUANTITY_BLOCKED",
                "Case-scoped tables unavailable; analytical mesh queried independently",
                error=error)
        return manifest
    _recover_frame_lines(sap, out, manifest, log=log)
    return manifest


def _set_quantity_table_selection(db, cases, combo):
    """Select the load cases and the single gravity combination for native table display.

    Args:
        db: ETABS ``DatabaseTables`` object.
        cases: Load case names to display (may be empty).
        combo: Gravity combination name.
    Raises:
        RuntimeError: when ETABS returns a non-zero code for either selection.
    """
    for method, values in ((db.SetLoadCasesSelectedForDisplay, cases),
                           (db.SetLoadCombinationsSelectedForDisplay, [combo])):
        code = method(values)
        if isinstance(code, (tuple, list)):
            code = code[-1]
        if code not in (0, None):
            raise RuntimeError("Native database gravity selection failed: " + str(code))


def _export_gravity_tables(sap, out, gravity_combo, mesh, *, log=None,
                           private_gravity_case_names=None):
    """Export native tables with the gravity combination pinned.

    On the default path the previous display selection is snapshotted and restored afterwards;
    with ``private_gravity_case_names`` nothing is snapshotted and nothing is restored.

    Args:
        sap: ETABS ``SapModel`` object.
        out: Output folder (``Path``).
        gravity_combo: Native gravity combination name.
        mesh: Summary returned by ``_export_analytical_mesh``.
        log: Optional logging callable.
        private_gravity_case_names: Optional pair of native Dead and Live case names for a
            disposable working copy; when None the existing display selection is snapshotted.
    Returns:
        The quantity manifest dictionary written by ``_export_tables``.
    Raises:
        RuntimeError: when the combination display selection is unavailable or the read-back
            selection differs from the request.
        ValueError: when the private case names are not exactly Dead and Live.
    """
    from components.validation.etabs_eq_pdelta_native_extract import (
        _db_display_snapshot, _db_restore)
    db = sap.DatabaseTables
    before = None
    cases = []
    if private_gravity_case_names is None:
        before = _db_display_snapshot(sap)
        if not before["combos_available"]:
            raise RuntimeError("Native database combination display selection unavailable")
    else:
        cases = list(private_gravity_case_names)
        if len(cases) != 2 or {name.strip().casefold() for name in cases} != {"dead", "live"}:
            raise ValueError("Private gravity selection requires native Dead and Live constituents")
    try:
        _set_quantity_table_selection(db, cases, gravity_combo)
        selected = _db_display_snapshot(sap)
        if set(selected["cases"]) != set(cases) or selected["combos"] != [gravity_combo]:
            raise RuntimeError("Native database display selection differs from requested gravity combination")
        return _export_tables(sap, out, log=log, selection=selected, analytical_mesh=mesh)
    finally:
        _db_restore(sap, before)


def _capture_line_axes(api, elements):
    """Capture raw CSI line-element matrices exactly once per analytical ID.

    Args:
        api: Native LineElm interface; elements: validated native mesh rows.
    Returns:
        Separate axis evidence summary; each line row gets a raw matrix or null.
    References:
        [REF docs/source/components/validation/etabs_native_quantity_tables.py.md]
    Limitations:
        Matrix ordering and physical section axes remain native-review items.
        No object-axis fallback, inferred direction or equivalence approval.
        Connectivity status is independent of this additive axis capture.
    """
    import math
    errors = []
    count = captured = 0
    for row in elements:
        if row["kind"] != "LINE_ELM":
            continue
        count += 1
        row["transformation_matrix_raw"] = None
        try:
            raw = api.GetTransformationMatrix(row["id"])
            if (not isinstance(raw, (list, tuple)) or len(raw) != 2
                    or type(raw[-1]) is bool or raw[-1] != 0):
                raise ValueError("Unexpected native LineElm transformation return")
            values = list(raw[0])
            if (len(values) != 9 or any(isinstance(v, bool) or
                    not isinstance(v, (int, float)) for v in values)):
                raise ValueError("Expected nine numeric direction cosines")
            values = [float(v) for v in values]
            if not all(math.isfinite(v) for v in values):
                raise ValueError("Nonfinite line transformation")
            # A proper orthogonal matrix is required in either row/column layout.
            x, y, z = (values[i:i+3] for i in (0, 3, 6))
            axes = (x, y, z)
            if (any(abs(math.fsum(u*v for u,v in zip(a,b)) - float(i==j)) > 1e-8
                    for i,a in enumerate(axes) for j,b in enumerate(axes))
                    or math.dist((x[1]*y[2]-x[2]*y[1], x[2]*y[0]-x[0]*y[2],
                                  x[0]*y[1]-x[1]*y[0]), z) > 1e-8):
                raise ValueError("Line transformation is not right-handed orthonormal")
        except Exception as exc:
            errors.append({"id": row["id"], "error": type(exc).__name__ + ": " + str(exc)})
        else:
            row["transformation_matrix_raw"] = values
            captured += 1
    return {"status": ("RAW_LINE_AXES_CAPTURED_NOT_EQUIVALENCE" if count and captured == count
                       else "PARTIAL_OR_MISSING_LINE_AXES"),
            "line_count": count, "captured_count": captured,
            "missing_count": count-captured, "errors": errors,
            "matrix_layout": "RAW_NATIVE_ORDER_NOT_INTERPRETED"}


def extract_analytical_mesh(sap, *, log=None):
    """[REF docs/source/components/validation/etabs_native_quantity_tables.py.md]

    Read generated analysis elements, NOT PointObj/FrameObj/AreaObj topology.
    Caller has an analyzed ETABS model and verified kN-m-C present units.
    CSI public API returns named constraints, not necessarily the solver's
    internally condensed edge equations. No fixity or MPC is synthesized.
    """
    import math
    def get(raw, n, label):
        """Return the output items of a CSI call that ended with return code 0.

        Args:
            raw: COM return value.
            n: Expected number of output items before the return code.
            label: Call description used in the error text.
        Raises:
            ValueError: on an unexpected tuple length or a non-zero return code.
        """
        if (not isinstance(raw,(list,tuple)) or len(raw)!=n+1
                or raw[-1]!=0):
            raise ValueError(label+": unexpected native return "+repr(raw)[:200])
        return raw[:-1]
    def names(api,label):
        """Return the validated name list of an analytical element collection.

        Args:
            api: Collection object exposing ``GetNameList``.
            label: Collection label used in error messages.
        Raises:
            ValueError: when the count differs from the returned names, or names are blank or
                duplicated.
        """
        count,values=get(api.GetNameList(),2,label+".GetNameList")
        vals=list(values or [])
        valid=[v for v in vals if isinstance(v,str) and v.strip()]
        if int(count)!=len(vals) or len(set(valid))!=len(vals):
            raise ValueError(
                f"{label}: invalid analytical names (count={count}, returned={len(vals)}, "
                f"valid={len(valid)}, unique={len(set(valid))})")
        return vals
    if int(sap.GetPresentUnits())!=6:
        raise ValueError("Analytical mesh extraction requires verified kN-m-C units")
    point_api=sap.PointElm
    points={}; errors=[]
    def capture(row,key,fn):
        """Store ``fn()`` in ``row[key]`` or record the error and store None.

        Args:
            row: Row dict with ``kind`` and ``id``.
            key: Field name to fill.
            fn: Zero-argument callable reading the field.
        """
        try:
            row[key]=fn()
        except Exception as exc:
            row[key]=None
            errors.append(dict(kind=row["kind"],id=row["id"],field=key,
                               error=type(exc).__name__+": "+str(exc)))
    def point_xyz(n):
        """Return the finite analytical point coordinates [x, y, z] in metres.

        Args:
            n: Analytical point name.
        Raises:
            ValueError: when a coordinate is not finite.
        """
        vals=list(map(float,get(point_api.GetCoordCartesian(n),3,"PointElm.GetCoordCartesian")))
        if not all(math.isfinite(v) for v in vals):
            raise ValueError("Nonfinite analytical coordinates")
        return vals
    def restraint(n):
        """Return the six restraint flags of an analytical point as booleans.

        Args:
            n: Analytical point name.
        Raises:
            ValueError: when the flags are not six values of 0, 1 or bool.
        """
        flags,=get(point_api.GetRestraint(n),1,"PointElm.GetRestraint")
        if len(flags)!=6 or any(x not in (0,1,False,True) for x in flags):
            raise ValueError("Expected six analytical restraint flags")
        return [bool(x) for x in flags]
    def constraints(n):
        """Return the named constraints assigned to an analytical point.

        Args:
            n: Analytical point name.
        Returns:
            List of constraint names.
        Raises:
            ValueError: on array length mismatch, a different point name or a blank constraint name.
        """
        count,point_names,labels=get(point_api.GetConstraint(n),3,"PointElm.GetConstraint")
        point_names=list(point_names or []); labels=list(labels or [])
        if int(count)!=len(point_names) or len(labels)!=len(point_names):
            raise ValueError("Analytical constraint array length mismatch")
        if any(str(p)!=n for p in point_names) or any(not str(c) for c in labels):
            raise ValueError("Unexpected analytical constraint point or name")
        return [str(c) for c in labels]
    def point_object(n):
        """Return the parent object name and object type of an analytical point.

        Args:
            n: Analytical point name.
        """
        obj,kind=get(point_api.GetObj(n),2,"PointElm.GetObj")
        return dict(name=str(obj),object_type=int(kind))
    def axes(n):
        """Return the nine raw transformation-matrix values of an analytical point.

        Args:
            n: Analytical point name.
        Raises:
            ValueError: when the matrix does not have nine finite values.
        """
        raw,=get(point_api.GetTransformationMatrix(n),1,"PointElm.GetTransformationMatrix")
        vals=list(map(float,raw))
        if len(vals)!=9 or not all(math.isfinite(v) for v in vals):
            raise ValueError("Invalid analytical point transformation matrix")
        return vals

    for i,n in enumerate(names(point_api,"PointElm"),1):
        row=dict(kind="POINT_ELM",id=n)
        for key,fn in (("xyz_m",point_xyz),("restraints_local",restraint),
                       ("constraint_names",constraints),("source_object",point_object),
                       ("transformation_matrix_raw",axes)):
            capture(row,key,lambda fn=fn:fn(n))
        points[n]=row
        if log and i%1000==0:
            log("ETABS_ANALYTICAL_MESH_PROGRESS","Read analytical point elements",count=i)
    if not points:
        raise ValueError("No generated analytical point elements; analyze source first")

    def area_nodes(api,n):
        """Return the point names of an analytical area element.

        Args:
            api: ``AreaElm`` object.
            n: Area element name.
        Raises:
            ValueError: when the element does not have 3 or 4 points matching the reported count.
        """
        count,raw=get(api.GetPoints(n),2,"AreaElm.GetPoints")
        ns=list(map(str,raw or []))
        if int(count)!=len(ns) or len(ns) not in (3,4):
            raise ValueError("Unsupported analytical area connectivity")
        return ns
    def line_nodes(api,n):
        """Return the two point names of an analytical line element.

        Args:
            api: ``LineElm`` object.
            n: Line element name.
        """
        return list(map(str,get(api.GetPoints(n),2,"LineElm.GetPoints")))
    def checked_nodes(ns):
        """Return the node names after checking they are distinct and among the captured points.

        Args:
            ns: List of analytical point names.
        Raises:
            ValueError: when a name is duplicated or not a captured point.
        """
        if len(set(ns))!=len(ns) or any(n not in points for n in ns):
            raise ValueError("Missing or duplicate analytical endpoint")
        return ns
    def area_parent(api,n):
        """Return the parent object of an analytical area element.

        Args:
            api: ``AreaElm`` object.
            n: Area element name.
        Raises:
            ValueError: when the parent name is empty.
        """
        obj,=get(api.GetObj(n),1,"AreaElm.GetObj")
        if not str(obj):raise ValueError("Missing analytical area parent")
        return dict(name=str(obj))
    def line_parent(api,n):
        """Return the parent object, type and raw end distances of an analytical line element.

        Args:
            api: ``LineElm`` object.
            n: Line element name.
        Raises:
            ValueError: when the parent name is empty or a distance is not finite.
        """
        obj,kind,i,j=get(api.GetObj(n),4,"LineElm.GetObj")
        i,j=float(i),float(j)
        if not str(obj) or not all(math.isfinite(x) for x in (i,j)):
            raise ValueError("Invalid analytical line parent")
        return dict(name=str(obj),object_type=int(kind),relative_distances_raw=[i,j])
    elements=[]
    incomplete_families=[]
    line_api = None
    for kind,attribute,nodes_fn,parent_fn in (
        ("AREA_ELM","AreaElm",area_nodes,area_parent),
        ("LINE_ELM","LineElm",line_nodes,line_parent)):
        try:
            api=getattr(sap,attribute)
            element_names=names(api,kind)
        except Exception as exc:
            incomplete_families.append(kind)
            errors.append(dict(kind=kind,id=None,field="name_list",
                               error=type(exc).__name__+": "+str(exc)))
            continue
        if kind == "LINE_ELM":
            line_api = api
        for i,n in enumerate(element_names,1):
            row=dict(kind=kind,id=n)
            capture(row,"points",lambda:checked_nodes(nodes_fn(api,n)))
            capture(row,"source_object",lambda:parent_fn(api,n))
            elements.append(row)
            if log and i%1000==0:
                log("ETABS_ANALYTICAL_MESH_PROGRESS","Read "+kind,count=i)
    if not elements and not incomplete_families:
        raise ValueError("No generated analytical line/area elements")
    line_axis_capture = _capture_line_axes(line_api, elements)
    groups={}
    for row in points.values():
        for c in row["constraint_names"] or []:
            groups.setdefault(c,[]).append(row["id"])
    base=min((p["xyz_m"][2] for p in points.values() if p["xyz_m"] is not None),default=None)
    base_points=[p["id"] for p in points.values() if p["xyz_m"] is not None and
                 abs(p["xyz_m"][2]-base)<=1e-6] if base is not None else []
    return dict(schema="etabs-analytical-mesh-native-v1",
                status=("PARTIAL_NATIVE_API_EVIDENCE" if errors else
                        "NATIVE_ANALYTICAL_CONNECTIVITY_CAPTURED_NOT_EQUIVALENCE"),
                units="kN,m,C",engineering_acceptance="NOT_VERIFIED",
                points=list(points.values()),elements=elements,
                point_count=len(points),area_element_count=sum(e["kind"]=="AREA_ELM" for e in elements),
                line_element_count=sum(e["kind"]=="LINE_ELM" for e in elements),
                incomplete_element_families=incomplete_families,
                base_elevation_m=base,base_analytical_point_ids=base_points,
                named_constraint_membership=groups,errors=errors,
                line_axis_capture=line_axis_capture,
                internal_mpc_coefficients="NOT_RECOVERED_BY_NAMED_CONSTRAINT_QUERY",
                limitations=["Native point restraints are local-axis assignments, not physical foundation classification.",
                             "Generated point objects may share coordinates; do not merge by XYZ.",
                             "Named constraints do not establish internal automatic shell-edge MPC coefficients.",
                             "Public CSI 2016 signatures require native ETABS v23 COM qualification."])


def _export_tables(sap,output_dir,*,log=None,selection=None,analytical_mesh=None):
    """Capture selected native table records, no geometry/weight assumptions.

    This is diagnostic extraction, not a material list solver and does not
    independently prove the ETABS object weight convention.
    
    [REF docs/source/components/validation/etabs_native_quantity_tables.py.md]
    """
    from components.inputs.project_output_layout import sha256_file
    out=Path(output_dir)
    out.mkdir(parents=True,exist_ok=True)
    catalog=_table_catalog(sap)
    catalog_path = out / "ETABS_NATIVE_ALL_TABLE_NAMES.json"
    catalog_path.write_text(
        json.dumps(catalog,indent=2),encoding="utf-8")
    status=[]
    used=set()
    for table in catalog:
        name=table["name"].lower()
        key=table["key"].lower()
        families=evidence_families(table)
        if not families and not any(word in name or word in key for word in KEYWORDS):
            continue
        source_key=table["key"]
        if source_key in used:continue
        used.add(source_key)
        entry={"table_key":source_key,"display_name":table["name"],
               "status":"NOT_EXTRACTED","evidence_families":families}
        try:
            fields,records=_get_native_table(sap,source_key)
            # Stable filename from source key hash; never allow path traversal
            # or table-title collision.
            name_safe="etabs_table_"+hashlib.sha256(
                source_key.encode("utf-8")).hexdigest()[:16]+".csv"
            file=out/name_safe
            with file.open("w",encoding="utf-8-sig",newline="") as handle:
                writer=csv.writer(handle)
                writer.writerow(fields)
                writer.writerows(records)
            entry.update(status="EXPORTED_RAW_NOT_NORMALIZED",
                         file=name_safe,fields=fields,records=len(records),
                         sha256=sha256_file(file))
        except Exception as exc:
            entry.update(status="UNAVAILABLE_OR_API_ERROR",
                         error=type(exc).__name__+": "+str(exc))
        status.append(entry)
        if log:
            log("ETABS_NATIVE_QUANTITY_TABLE",
                source_key,status=entry["status"],
                records=entry.get("records"),error=entry.get("error"))
    manifest = _quantity_manifest(
        catalog, status, selection=selection, analytical_mesh=analytical_mesh)
    manifest["table_catalog"] = dict(file=catalog_path.name, sha256=sha256_file(catalog_path))
    _write_quantity_manifest(out, manifest)
    return manifest


def _export_analytical_mesh(sap, out, *, log=None):
    """Query the native analytical mesh and write it, even when the query fails.

    Args:
        sap: ETABS ``SapModel`` object.
        out: Output folder (``Path``).
        log: Optional logging callable.
    Returns:
        Summary dictionary from ``_write_analytical_mesh``. A failed query is written as
        NATIVE_ANALYTICAL_MESH_UNAVAILABLE with the error text and engineering acceptance
        NOT_VERIFIED.
    """
    try:
        mesh = extract_analytical_mesh(sap, log=log)
    except Exception as exc:
        mesh = dict(status="NATIVE_ANALYTICAL_MESH_UNAVAILABLE",
                    engineering_acceptance="NOT_VERIFIED",
                    error=type(exc).__name__ + ": " + str(exc))
    return _write_analytical_mesh(out, mesh, log=log)


def _write_analytical_mesh(out, mesh, *, log=None):
    """Write the mesh JSON atomically and return its manifest summary.

    Args:
        out: Output folder (``Path``).
        mesh: Mesh dictionary from ``extract_analytical_mesh`` or an unavailable-status record.
        log: Optional logging callable.
    Returns:
        The mesh dictionary without bulk fields, plus file name, SHA-256 and error count.
    """
    from components.inputs.output_contract import atomic_json
    from components.inputs.project_output_layout import sha256_file

    path = out / "ETABS_NATIVE_ANALYTICAL_MESH.json"
    atomic_json(path, mesh)
    analytical = {k: v for k, v in mesh.items() if k not in
                  ("points", "elements", "named_constraint_membership",
                   "base_analytical_point_ids", "errors")}
    analytical.update(file=path.name, sha256=sha256_file(path),
                      error_count=len(mesh.get("errors", [])))
    if log:
        log("ETABS_ANALYTICAL_MESH", analytical["status"],
            point_count=mesh.get("point_count"), error_count=analytical["error_count"])
    return analytical


def _recover_frame_lines(sap, out, manifest, *, log=None):
    """Try to recover the line elements from the native frame table when the API listing failed.

    Applies only when LINE_ELM is the single incomplete family. The table and mesh file hashes
    are re-checked, the table is validated against independent native counts, and the result is
    recorded in the manifest as recovered or BLOCKED. The manifest is rewritten in both cases.

    Args:
        sap: ETABS ``SapModel`` object.
        out: Output folder (``Path``).
        manifest: Quantity manifest dictionary, updated in place.
        log: Optional logging callable.
    """
    summary = manifest["analytical_mesh_api"]
    if summary.get("incomplete_element_families") != ["LINE_ELM"]:
        return
    table = next((row for row in manifest["table_exports"]
                  if row["table_key"] == "Objects and Elements - Frames"
                  and row["status"] == "EXPORTED_RAW_NOT_NORMALIZED"), None)
    if table is None:
        return
    try:
        encoded = (out / table["file"]).read_bytes()
        raw_mesh = (out / summary["file"]).read_bytes()
        if any(hashlib.sha256(data).hexdigest() != digest for data, digest in (
                (encoded, table["sha256"]), (raw_mesh, summary["sha256"]))):
            raise ValueError("Native frame table or API mesh hash changed")
        mesh = json.loads(raw_mesh)
        reader = csv.DictReader(io.StringIO(encoded.decode("utf-8-sig"), newline=""))
        if not {"ElmName", "ObjType", "ObjName", "ElmJtI", "ElmJtJ"}.issubset(reader.fieldnames or []):
            raise ValueError("Native frame table lacks explicit element, parent or joint fields")
        rows = list(reader)
        if len(rows) != table["records"] or any(row["ObjType"] not in {"Frame", "Shell"} for row in rows):
            raise ValueError("Unexpected native frame table row count or object family")
        frames = [row for row in rows if row["ObjType"] == "Frame"]
        if not frames or len(frames) != sap.LineElm.Count():
            raise ValueError("Frame row count differs from independent native line element count")
        count, authors = _tuple_success(sap.FrameObj.GetNameList(), 3, "FrameObj.GetNameList")[:2]
        parents = set(authors)
        if len(authors) != count or len(parents) != count:
            raise ValueError("Native frame object identities are incomplete or duplicated")
        points = {row["id"] for row in mesh["points"]}
        ids = set()
        recovered = []
        for row in frames:
            name, parent = row["ElmName"], row["ObjName"]
            i, j = row["ElmJtI"], row["ElmJtJ"]
            if not name or name in ids or parent not in parents or i == j or not {i, j} <= points:
                raise ValueError("Unresolved native frame element, endpoint or parent identity")
            ids.add(name)
            recovered.append(dict(kind="LINE_ELM", id=name, points=[i, j],
                                  source_object={"name": parent}))
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, AttributeError) as exc:
        manifest["frame_line_recovery"] = dict(status="BLOCKED", error=str(exc))
    else:
        mesh["elements"].extend(recovered)
        mesh["line_axis_capture"] = _capture_line_axes(sap.LineElm, recovered)
        mesh.update(line_element_count=len(recovered), incomplete_element_families=[],
                    status="NATIVE_FRAME_TABLE_AND_API_MESH_CAPTURED_NOT_EQUIVALENCE",
                    frame_line_recovery=dict(
                        status="RECOVERED_FROM_VERIFIED_NATIVE_TABLE",
                        table_sha256=table["sha256"], line_element_count=len(recovered),
                        excluded_shell_rows=len(rows)-len(recovered)))
        manifest["analytical_mesh_api"] = _write_analytical_mesh(out, mesh, log=log)
    _write_quantity_manifest(out, manifest)


def _quantity_manifest(catalog, status, *, selection=None, analytical_mesh=None, table_error=None):
    """Build the raw native quantity manifest, with per-family coverage and fixed limitations.

    Args:
        catalog: Table catalog entries.
        status: Per-table export status dictionaries.
        selection: Display-selection read-back snapshot, or None when not pinned.
        analytical_mesh: Mesh summary, or None when not requested.
        table_error: Error text when gravity-scoped tables were unavailable.
    Returns:
        Manifest dictionary; every family coverage entry carries engineering_acceptance
        NOT_VERIFIED.
    """
    coverage={}
    for family in EVIDENCE_FAMILIES:
        entries=[row for row in status if family in row["evidence_families"]]
        nonempty=[row["table_key"] for row in entries
                  if row.get("status")=="EXPORTED_RAW_NOT_NORMALIZED" and row.get("records",0)>0]
        coverage[family]=dict(
            status=("RAW_NONEMPTY_CANDIDATES_REQUIRE_REVIEW" if nonempty else
                    "CATALOG_PRESENT_NO_NONEMPTY_EVIDENCE" if entries else "NO_CATALOG_CANDIDATES"),
            catalog_candidates=[row["table_key"] for row in entries],
            nonempty_tables=nonempty,
            engineering_acceptance="NOT_VERIFIED")
    display_status = "NOT_PINNED_RAW_TABLES_ONLY"
    if table_error:
        display_status = "GRAVITY_SCOPED_TABLES_UNAVAILABLE"
    elif selection is not None:
        display_status = ("GRAVITY_COMBO_AND_CONSTITUENT_CASES_READBACK_VERIFIED" if selection["cases"]
                          else "GRAVITY_COMBO_READBACK_VERIFIED")
    return {
        "schema":"etabs-native-quantity-raw-v1",
        "analytical_mesh_api":analytical_mesh or dict(
            status="NOT_REQUESTED_UNSCOPED_EXPORT", engineering_acceptance="NOT_VERIFIED"),
        "display_selection":selection,
        "display_selection_status":display_status,
        "table_error":table_error,
        "engineering_evidence_coverage":coverage,
        "status":("NATIVE_QUANTITY_TABLES_BLOCKED" if table_error
                  else "RAW_NATIVE_TABLES_NO_AUTOMATIC_SELF_WEIGHT_ACCEPTANCE"),
        "units":"As displayed in ETABS at time of extraction; inspect fields",
        "model_identity":"See matching direct ETABS gravity JSON and log",
        "available_table_count":len(catalog),
        "selected_table_count":len(status),
        "table_exports":status,
        "limitations":[
            "Verify the exact native End Length Offsets Self Weight Option field per object; Auto is not a proven clear-span or gross weight policy.",
            "Top-center frame and Top slab insertion locations change physical solid intersections; the current centered-box overlap calculation is not validated for them.",
            "Material List table existence and columns vary by ETABS version.",
            "Frame, shell and slab model-object quantities need per-source ID alignment.",
            "No load was modified, and no ETABS Self Weight Option inferred.",
            "A zero result or missing table is not evidence of zero self weight.",
            "Native EQX/EQY nonlinear-case, stiffness dependency and story result tables may be unavailable unless the relevant cases have finished analysis and are selected for output.",
            "Native response tables may include envelopes, multiple steps, local axes and duplicate story rows; raw records must not be compared until aligned to the same case, step, coordinate and eccentricity.",
            "Original NBC 105 Aw/T1 values must come from the authoritative original workbook, not reconstructed from these raw results.",
        ],
    }

def _write_quantity_manifest(out, manifest):
    """Write the quantity manifest JSON atomically into ``out``.

    Args:
        out: Output folder (``Path``).
        manifest: Manifest dictionary.
    """
    from components.inputs.output_contract import atomic_json

    atomic_json(out / "ETABS_NATIVE_QUANTITY_MANIFEST.json", manifest)


def _start_native_quantity_attempt(out):
    """Preserve any prior manifest under a content-hash name and reset the current one.

    Does nothing when the folder or manifest is a symbolic link or the manifest does not exist.

    Args:
        out: Output folder (``Path``).
    Raises:
        ValueError: when a historical file of the same hash name has different content.
    """
    manifest = out / "ETABS_NATIVE_QUANTITY_MANIFEST.json"
    if out.is_symlink() or manifest.is_symlink() or not manifest.is_file():
        return
    prior = manifest.read_bytes()
    digest = hashlib.sha256(prior).hexdigest()[:16]
    historical = manifest.with_name(f"ETABS_NATIVE_QUANTITY_MANIFEST_{digest}.json")
    try:
        with historical.open("xb") as stream:
            stream.write(prior)
    except FileExistsError:
        if historical.is_symlink() or historical.read_bytes() != prior:
            raise ValueError("Historical native quantity manifest identity conflict")
    _write_quantity_manifest(out, _quantity_manifest(
        [], [], table_error="Current comparison has not captured native quantities"))


def compare_analytical_mesh(native, solved, domain, *, tolerance_m=1e-6):
    """[REF docs/source/components/validation/etabs_native_quantity_tables.py.md]

    Compare actual generated cells and shared point connectivity without
    remeshing or merging duplicate locations. Caller must verify source EDB
    and solver input hashes. Matching is mutual-unique within a Euclidean
    tolerance, restricted to nodes incident on captured structural elements.
    Exact cyclic boundary ordering is checked (reversal separately counted).
    No constraint, constitutive, or force equivalence is inferred.
    """
    import math
    from collections import defaultdict
    from itertools import product
    if not math.isfinite(tolerance_m) or tolerance_m<=0:
        raise ValueError("Positive finite coordinate tolerance required")
    if native.get("schema")!="etabs-analytical-mesh-native-v1" or native.get("units")!="kN,m,C":
        raise ValueError("Native analytical mesh unavailable or incompatible")
    if native.get("incomplete_element_families"):
        raise ValueError("Native analytical element enumeration incomplete: "
                         + ", ".join(native["incomplete_element_families"]))
    if solved.get("ok") is not True:
        raise ValueError("Successful OpenSees solve required")
    def unique(rows,key):
        """Index rows by a key and reject duplicate identities.

        Args:
            rows: Iterable of row dicts.
            key: Callable returning the identity of a row.
        Raises:
            ValueError: on a duplicate identity.
        """
        out={}
        for row in rows:
            k=key(row)
            if k in out:raise ValueError("Duplicate mesh identity: "+str(k))
            out[k]=row
        return out
    def xyz(v):
        """Return a finite coordinate triple as floats.

        Args:
            v: Sequence of three coordinates (m).
        Raises:
            ValueError: when missing, not three values or not finite.
        """
        if v is None or len(v)!=3:raise ValueError("Missing mesh coordinates")
        v=tuple(map(float,v))
        if not all(math.isfinite(x) for x in v):raise ValueError("Nonfinite mesh coordinates")
        return v
    np=unique(native["points"],lambda row:str(row["id"]))
    op=unique(solved["nodes"],lambda row:int(row["tag"]))
    ne=unique(native["elements"],lambda row:(row["kind"],str(row["id"])))
    oe=unique(solved["elements"],lambda row:int(row["tag"]))
    mapping={}
    for kind,items in (("LINE_ELM",domain["frames"]),("AREA_ELM",domain["shells"])):
        for row in items:
            tag=100001+len(mapping)
            ns=tuple(map(int,row["nodes"]))
            if tag not in oe or ns!=tuple(map(int,oe[tag]["nodes"])):
                raise ValueError("Source-to-solved element crosswalk mismatch")
            mapping[tag]=(kind,str(row["object"]),ns)
    if not mapping or set(mapping)!=set(oe) or not ne:
        raise ValueError("Incomplete structural element crosswalk")
    nrows={}
    for key,row in ne.items():
        ns=tuple(map(str,row["points"] or []))
        parent=row.get("source_object") or {}
        if (key[0] not in ("LINE_ELM","AREA_ELM") or not parent.get("name")
            or len(ns) not in ((2,) if key[0]=="LINE_ELM" else (3,4))
            or len(set(ns))!=len(ns) or any(n not in np for n in ns)):
            raise ValueError("Incomplete native element geometry: "+str(key))
        nrows[key]=(key[0],str(parent["name"]),ns)
    # Shared nodes have one immutable coordinate record. Validate once per
    # incident ID in first-seen order, not once per element incidence.
    native_incident = dict.fromkeys(n for _,_,ns in nrows.values() for n in ns)
    solved_incident = dict.fromkeys(n for _,_,ns in mapping.values() for n in ns)
    nxyz={n:xyz(np[n]["xyz_m"]) for n in native_incident}
    oxyz={n:xyz([op[n][k] for k in ("x_m","y_m","z_m")])
          for n in solved_incident}
    def cell(p):return tuple(math.floor(x/tolerance_m) for x in p)
    buckets=defaultdict(list)
    for n,p in oxyz.items():buckets[cell(p)].append(n)
    shifts=list(product((-1,0,1),repeat=3))
    candidates={}; reverse=defaultdict(list)
    for n,p in nxyz.items():
        c=cell(p)
        matches=[m for shift in shifts
                 for m in buckets.get(tuple(x+y for x,y in zip(c,shift)),[])
                 if math.dist(p,oxyz[m])<=tolerance_m]
        candidates[n]=matches
        for m in matches:reverse[m].append(n)
    pairs={n:ms[0] for n,ms in candidates.items()
           if len(ms)==1 and len(reverse[ms[0]])==1}
    def cycles(ns):
        """Return all cyclic rotations of a node sequence.

        Args:
            ns: Tuple of node identifiers.
        """
        return [ns[i:]+ns[:i] for i in range(len(ns))]
    def signature(kind,parent,ns):
        """Return an orientation-independent signature of an element boundary.

        Args:
            kind: LINE_ELM or AREA_ELM.
            parent: Parent object name.
            ns: Boundary node identifiers in order.
        Returns:
            Tuple of kind, parent and the smallest rotation of the sequence or its reverse.
        """
        return (kind,parent,min(cycles(ns)+cycles(ns[::-1])))
    index=defaultdict(list)
    for tag,(kind,parent,ns) in mapping.items():
        index[signature(kind,parent,ns)].append(tag)
    matches={}; attempted=defaultdict(list)
    for key,(kind,parent,ns) in nrows.items():
        if all(n in pairs for n in ns):
            match=index.get(signature(kind,parent,tuple(pairs[n] for n in ns)),[])
            if len(match)==1:attempted[match[0]].append(key)
    for tag,keys in attempted.items():
        if len(keys)==1:matches[keys[0]]=tag
    groups=defaultdict(lambda:dict(etabs_count=0,opensees_count=0,matched=0))
    for kind,parent,ns in nrows.values():groups[kind,parent]["etabs_count"]+=1
    for kind,parent,ns in mapping.values():groups[kind,parent]["opensees_count"]+=1
    reversed_cells=[]
    line_end_pairs=[]
    for key,tag in matches.items():
        kind,parent,ns=nrows[key]; groups[kind,parent]["matched"]+=1
        mapped=tuple(pairs[n] for n in ns)
        solved_nodes=mapping[tag][2]
        if kind=="AREA_ELM" and mapped not in cycles(solved_nodes):
            reversed_cells.append(dict(native_id=key[1],opensees_tag=tag))
        if kind=="LINE_ELM":
            # The exact parent/connectivity match already excludes ambiguous
            # identities. Node orientation is not a physical cut-face proof.
            same = mapped == solved_nodes
            if not same and mapped != solved_nodes[::-1]:
                raise ValueError("Unexpected matched line endpoint order")
            ends = []
            for i,(n,m) in enumerate(zip(ns,mapped)):
                ends.append(dict(native_end=("I","J")[i],
                                 opensees_end=("I","J")[i if same else 1-i],
                                 native_point_id=n,opensees_node_tag=m,
                                 native_xyz_m=list(nxyz[n]),
                                 opensees_xyz_m=list(oxyz[m])))
            line_end_pairs.append(dict(native_id=key[1],opensees_tag=tag,
                source_object=parent,orientation="SAME" if same else "REVERSED",
                ends=ends,reference_point_kind="ANALYTICAL_NODE_NOT_FORCE_SECTION",
                section_equivalence="NOT_VERIFIED"))
    # Independently assess whether different refinements cover the same
    # parent geometry. Never replace exact connectivity with area parity.
    nby=defaultdict(list);oby=defaultdict(list)
    for kind,parent,ns in nrows.values():
        nby[kind,parent].append([nxyz[n] for n in ns])
    for kind,parent,ns in mapping.values():
        oby[kind,parent].append([oxyz[n] for n in ns])
    coverage={key:_mesh_coverage(key[0],nby[key],oby[key],tolerance_m)
              for key in groups}
    coverage_counts=defaultdict(int)
    for row in coverage.values():coverage_counts[row["status"]]+=1
    matched_tags=set(matches.values())
    matched_nodes=set(pairs.values())
    complete=(len(matches)==len(ne)==len(oe) and len(pairs)==len(nxyz)==len(oxyz))
    return dict(status="CONNECTIVITY_MATCHED_DIAGNOSTIC" if complete else "CONNECTIVITY_MISMATCH_OR_AMBIGUITY",
                engineering_acceptance="NOT_VERIFIED",tolerance_m=tolerance_m,
                native_elements=len(ne),opensees_elements=len(oe),matched_elements=len(matches),
                native_incident_points=len(nxyz),opensees_incident_points=len(oxyz),
                matched_points=len(pairs),maximum_coordinate_residual_m=max(
                    (math.dist(nxyz[n],oxyz[m]) for n,m in pairs.items()),default=None),
                point_pairs=[dict(native_id=n,opensees_tag=m) for n,m in pairs.items()],
                ambiguous_native_points=[dict(native_id=n,candidates=ms) for n,ms in candidates.items()
                    if ms and n not in pairs],
                unmatched_native_points=[n for n,ms in candidates.items() if not ms],
                unmatched_opensees_points=sorted(set(oxyz)-matched_nodes),
                unmatched_native_elements=[dict(kind=k[0],id=k[1]) for k in ne if k not in matches],
                unmatched_opensees_elements=sorted(set(oe)-matched_tags),
                reversed_area_cycles=reversed_cells,
                line_end_pairs=line_end_pairs,
                element_pairs=[dict(kind=k[0],native_id=k[1],opensees_tag=t)
                               for k,t in matches.items()],
                geometry_coverage_counts=dict(coverage_counts),
                source_objects=[dict(kind=k[0],source_object=k[1],**v,
                                     geometric_coverage=coverage[k]) for k,v in sorted(groups.items())],
                limitations=["Only geometry and connectivity; area reversal is reported, not accepted as local-axis equivalence.",
                             "Nonincident analytical points and diaphragm masters are not matched by this test.",
                             "Named constraints and internal MPC coefficients require separate verification.",
                             "Different mesh density can be physically reasonable; mismatch is not automatic model rejection.",
                             "Coverage uses collinear intervals or convex coplanar cell intersections, not stiffness or MPC equivalence."])


def _mesh_coverage(kind, native_cells, solved_cells, tol):
    """[REF docs/source/components/validation/etabs_native_quantity_tables.py.md]

    Separate geometric coverage from exact connectivity. Convex coplanar
    triangle/quadrilateral patches and collinear line segments only. Pairwise
    intersections are summed only after checking overlap within each mesh;
    no union-area inference from total area alone. Pure Python, no remeshing.
    """
    import math
    from itertools import combinations
    if not native_cells or not solved_cells:
        return dict(status="MISSING_SOURCE_OBJECT_ON_ONE_SIDE")
    def sub(a,b):
        """Return the component-wise difference a - b."""
        return tuple(x-y for x,y in zip(a,b))
    def dot(a,b):
        """Return the dot product of two vectors."""
        return math.fsum(x*y for x,y in zip(a,b))
    def cross(a,b):
        """Return the 3-D cross product a x b."""
        return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
    def norm(a):
        """Return the Euclidean length of a vector."""
        return math.sqrt(dot(a,a))
    def unit(a):
        """Return the unit vector of ``a``.

        Raises:
            ValueError: when the length does not exceed the tolerance.
        """
        n=norm(a)
        if n<=tol:raise ValueError("Degenerate geometric axis")
        return tuple(x/n for x in a)
    origin=native_cells[0][0]
    try:
        u=unit(sub(native_cells[0][1],origin))
        span=max(norm(sub(p,origin)) for c in native_cells+solved_cells for p in c)
        if kind=="LINE_ELM":
            def interval(c):
                """Return the (start, end) interval of a collinear line cell on the reference axis.

                Raises:
                    ValueError: when the cell is not a collinear segment of non-degenerate length.
                """
                if len(c)!=2:raise ValueError("Non-line cell")
                vs=[sub(p,origin) for p in c]
                if any(norm(cross(v,u))>tol for v in vs):raise ValueError("Noncollinear frame segments")
                a,b=sorted(dot(v,u) for v in vs)
                if b-a<=tol:raise ValueError("Degenerate line length")
                return (a,b)
            n=[interval(c) for c in native_cells];s=[interval(c) for c in solved_cells]
            def measure(c):
                """Return the length of an interval (m)."""
                return c[1]-c[0]
            def intersect(a,b):
                """Return the overlap length of two intervals (m), never negative."""
                return max(0.,min(a[1],b[1])-max(a[0],b[0]))
            threshold=tol
            units="m"
        else:
            normal=unit(cross(u,sub(native_cells[0][2],origin)))
            v=cross(normal,u)
            def cross2(a,b):
                """Return the scalar 2-D cross product of two vectors."""
                return a[0]*b[1]-a[1]*b[0]
            def signed(poly):
                """Return the signed area of a 2-D polygon (m2); positive when counter-clockwise."""
                return .5*math.fsum(cross2(a,b) for a,b in zip(poly,poly[1:]+poly[:1]))
            threshold=8*tol*max(span,tol)
            def polygon(c):
                """Return a shell cell as a counter-clockwise convex 2-D polygon in the patch plane.

                Raises:
                    ValueError: for a cell that is not a triangle or quadrilateral, is not coplanar,
                        has zero area or is not convex.
                """
                if len(c) not in (3,4):raise ValueError("Unsupported shell cell")
                vs=[sub(p,origin) for p in c]
                if any(abs(dot(p,normal))>tol for p in vs):raise ValueError("Noncoplanar shell cells")
                poly=[(dot(p,u),dot(p,v)) for p in vs]
                area=signed(poly)
                if abs(area)<=tol*tol:raise ValueError("Degenerate shell area")
                if area<0:poly.reverse()
                edges=[sub(b,a) for a,b in zip(poly,poly[1:]+poly[:1])]
                if any(norm(e)<=tol for e in edges) or any(
                        cross2(a,b)<=0 for a,b in zip(edges,edges[1:]+edges[:1])):
                    raise ValueError("Nonconvex or invalid shell boundary")
                return poly
            n=[polygon(c) for c in native_cells];s=[polygon(c) for c in solved_cells]
            def measure(c):
                """Return the area of a polygon (m2)."""
                return abs(signed(c))
            def intersect(a,b):
                """Return the overlap area (m2) of two convex polygons.

                Uses Sutherland-Hodgman clipping.
                Shared edges have zero area and do not count as overlap.
                """
                # Sutherland-Hodgman convex polygon clipping. Shared edges
                # have zero area and are not treated as overlapping elements.
                out=list(a)
                for i,p in enumerate(b):
                    q=b[(i+1)%len(b)]; edge=sub(q,p)
                    prior=out;out=[]
                    if not prior:break
                    prev=prior[-1];dp=cross2(edge,sub(prev,p))
                    for cur in prior:
                        dc=cross2(edge,sub(cur,p))
                        if (dc>=0)!=(dp>=0):
                            t=dp/(dp-dc)
                            out.append(tuple(x+t*(y-x) for x,y in zip(prev,cur)))
                        if dc>=0:out.append(cur)
                        prev,dp=cur,dc
                return measure(out) if len(out)>=3 else 0.
            units="m2"
        total_n=math.fsum(map(measure,n));total_s=math.fsum(map(measure,s))
        overlap_n=math.fsum(intersect(a,b) for a,b in combinations(n,2))
        overlap_s=math.fsum(intersect(a,b) for a,b in combinations(s,2))
        record=dict(units=units,native_measure=total_n,opensees_measure=total_s,
                    native_internal_pair_overlap=overlap_n,opensees_internal_pair_overlap=overlap_s,
                    measure_screen_tolerance=threshold)
        if max(overlap_n,overlap_s)>threshold:
            return dict(record,status="INTERNAL_CELL_OVERLAP_NO_COVERAGE_ACCEPTANCE")
        common=math.fsum(intersect(a,b) for a in n for b in s)
        # Small roundoff below the explicitly reported screen is clamped only
        # for uncovered measure; raw overlap and totals remain available.
        missing=max(0.,total_n-common);extra=max(0.,total_s-common)
        return dict(record,status=("GEOMETRIC_COVERAGE_MATCHED_DIAGNOSTIC"
            if max(missing,extra,abs(total_n-total_s))<=threshold
            else "GEOMETRIC_COVERAGE_MISMATCH"),
            pair_intersection_measure=common,native_uncovered_measure=missing,
            opensees_extra_measure=extra)
    except ValueError as exc:
        return dict(status="UNSUPPORTED_OR_INVALID_GEOMETRY",reason=str(exc))
