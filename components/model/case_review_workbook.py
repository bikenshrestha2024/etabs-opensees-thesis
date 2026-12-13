"""Local, read-only Excel review of the JSON trees in a selected export case.

[REF docs/source/components/model/case_review_workbook.py.md]
"""
import argparse
import csv
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ERROR_CODES
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.hyperlink import Hyperlink

from components.nonlinear_time_history.wall_material_review import material_review


LINTEL_REGISTER = Path(__file__).resolve().parents[2] / 'engineering/model_candidates/lintel_wall_objects.json'
MODEL_DATA = 'OpenSees_Complete_Model_Data_V118.json'
CELL_CHUNK = 15000  # Supplementary characters can require two UTF-16 code units.
DATA_HEADERS = ('Export ID', 'JSON pointer', 'Type', 'Part', 'Value', 'JSON fragment')


def _append(sheet, row):
    # User data and JSON fragments must stay literal, including formulas and Excel error strings.
    values = []
    for value in row:
        if isinstance(value, str) and (value.startswith('=') or value in ERROR_CODES):
            cell = WriteOnlyCell(sheet, value)
            cell.data_type = 's'
            value = cell
        values.append(value)
    sheet.append(values)


def _data_link(sheet, data_sheet, first):
    link = WriteOnlyCell(sheet, data_sheet.title)
    link.hyperlink = Hyperlink(ref='A1', location=f"'{data_sheet.title}'!A{first}",
                               display=data_sheet.title)
    link.style = 'Hyperlink'
    return link


def _sheet_range(sheet, export_id, data_sheet, first, last):
    _append(sheet, (export_id, _data_link(sheet, data_sheet, first), first, last))


def _sheet(book, name, headers, rows=None, *, index=None, column_widths=None):
    sheet = book.create_sheet(name, index=index)
    sheet.freeze_panes = 'C2'
    sheet.sheet_view.showGridLines = False
    for index, heading in enumerate(headers, 1):
        width = (column_widths[index - 1] if column_widths is not None else
                 66 if heading in {'Source path', 'SHA-256', 'JSON fragment', 'Reference', 'Locator'} else 28)
        sheet.column_dimensions[get_column_letter(index)].width = width
    header = [WriteOnlyCell(sheet, value) for value in headers]
    for cell in header:
        cell.fill = PatternFill('solid', fgColor='233B50')
        cell.font = Font(name='Calibri', size=10, bold=True, color='FFFFFF')
    sheet.append(header)
    if rows is not None:
        count = 1
        source_columns = [i for i, heading in enumerate(headers) if heading in ('Source URL', 'DOI or report URL')]
        for row in rows:
            row = list(row)
            for i in source_columns:
                value = row[i]
                if isinstance(value, str) and value.startswith('https://'):
                    cell = WriteOnlyCell(sheet, value)
                    cell.hyperlink = value
                    cell.style = 'Hyperlink'
                    row[i] = cell
            _append(sheet, row)
            count += 1
        sheet.auto_filter.ref = f'A1:{get_column_letter(len(headers))}{count}'
    return sheet


def _items(value):
    if isinstance(value, dict):
        return value.items()
    if isinstance(value, list):
        return enumerate(value)
    return ()


def _pointer(parent, key):
    return parent + '/' + str(key).replace('~', '~0').replace('/', '~1')


def _records(data, path='', level=0, *, leaves_only=False):
    """Keep large collections navigable by record and small collections readable in one cell."""
    if isinstance(data, (dict, list)) and data and (leaves_only or level == 0 or len(data) > 30):
        for key, value in _items(data):
            yield from _records(value, _pointer(path, key), level + 1, leaves_only=leaves_only)
    else:
        yield path, data


def _record_rows(export_id, payload):
    for pointer, value in _records(payload):
        encoded = json.dumps(value, ensure_ascii=True, separators=(',', ':'))
        # Keep this column numeric for filtering. The JSON column preserves full precision.
        scalar = value if isinstance(value, (bool, float, int)) else None
        if isinstance(value, str) and len(value) <= CELL_CHUNK and all(ord(ch) >= 32 for ch in value):
            scalar = value
        if isinstance(value, int) and abs(value) >= 10**15:
            scalar = str(value)
        if isinstance(value, float) and not math.isfinite(value):
            scalar = str(value)
        for offset in range(0, len(encoded), CELL_CHUNK):
            yield (export_id, pointer, type(value).__name__, offset // CELL_CHUNK + 1,
                   scalar if offset == 0 else None, encoded[offset:offset + CELL_CHUNK])


def _relative_case(path):
    parts = path.parts
    stage = parts[0] if len(parts) > 1 else 'Case root'
    run = ''
    if 'RUNS' in parts[:-1]:
        after_runs = parts[parts.index('RUNS') + 1:-1]
        for part in after_runs:
            if re.search(r'(?:^|_)20\d{6}[T_]', part):
                return stage, part
        run = next((part for part in after_runs if re.match(r'(?i)^(?:run_?\d|(?:ULS|SLS)_Floor_)', part)),
                   '/'.join(after_runs))
    return stage, run


def _load(path):
    return json.loads(path.read_bytes())


def _area_rows(root, storeys):
    model_path = root / MODEL_DATA
    source_path = root / 'OpenSees_Area_Section_Assignment_Audit.json'
    map_path = root / 'OpenSees_Complete_Element_Map_V118.json'
    if not (source_path.is_file() and model_path.is_file() and map_path.is_file()):
        return (), (), (), ()
    model, source, tags = _load(model_path), _load(source_path), _load(map_path)
    candidate_list = _load(LINTEL_REGISTER)['objects'] if LINTEL_REGISTER.is_file() else []
    candidates = {row['id']: row for row in candidate_list}
    by_id = defaultdict(list)
    mesh_rows = []
    for index, cell in enumerate(model['shells'], 100001 + len(model['frames'])):
        area_id = str(cell['object'])
        mapped = index in tags.get(f'AREA:{area_id}', ())
        coords = [model['nodes'][str(node)] for node in cell['nodes']]
        elevations = [point[2] for point in coords]
        lo, hi = min(elevations), max(elevations)
        by_id[area_id].append((lo, hi, mapped, cell['area'], coords))
        mesh_rows.append((area_id, cell['category'], index, mapped, _compact(cell['nodes']),
                          cell['area'], round(lo, 9), round(hi, 9)))
    walls, slabs, lintels = [], [], []
    for area in source['assignments']:
        area_id = str(area['etabs_area_object'])
        category = area['geometry_category']
        cells = by_id.get(area_id, [])
        bottom = min((row[0] for row in cells), default=None)
        top = max((row[1] for row in cells), default=None)
        mapped = tags.get(f'AREA:{area_id}', ())
        status = 'Matched saved mesh' if cells and len(mapped) == len(cells) and all(
            row[2] for row in cells) else 'Review mapping'
        level = storeys.get(round(top, 9)) if top is not None else None
        candidate = candidates.get(area_id) if category == 'SHEAR WALL' else None
        row = (area_id, category, area['assigned_property'], area.get('material_name'), area.get('thickness_m'),
               f'Storey {level}' if level is not None else None, round(bottom, 9) if bottom is not None else None,
               round(top, 9) if top is not None else None, len(cells), status, sum(cell[3] for cell in cells))
        if category == 'FLOOR':
            slabs.append(row)
        elif category == 'SHEAR WALL':
            walls.append((*row, candidate['bay'] if candidate else None))
            if candidate:
                plan = [(x, y) for cell in cells for x, y, _ in cell[4]]
                span = max((math.dist(p, q) for p in plan for q in plan), default=None)
                depth = top - bottom if top is not None else None
                review = ('Registered opening lintel; verify reinforcement and wall-pier transfer'
                          if f'Story{level}' == candidate['story'] and status == 'Matched saved mesh'
                          else 'Review candidate IDs, storey and current mesh match')
                lintels.append((*row, candidate['bay'], candidate['story'],
                                round(span, 9) if span is not None else None,
                                round(depth, 9) if depth is not None else None,
                                span / depth if span and depth else None, review))
    return walls, slabs, lintels, mesh_rows


def _compact(value):
    return json.dumps(value, separators=(',', ':'))


def _case_files(root):
    """Use explicit archive members without extracting files to the case folder."""
    tar = shutil.which('tar')
    for path in sorted(root.rglob('*'), key=lambda p: (len(p.parts), p.as_posix().casefold(), p.as_posix())):
        suffix = path.suffix.lower()
        if suffix not in ('.json', '.zip', '.rar') or not path.is_file():
            continue
        relative = path.relative_to(root)
        try:
            path.resolve(strict=True).relative_to(root)
            if suffix == '.json':
                yield relative, '', path.read_bytes
            elif suffix == '.zip':
                with ZipFile(path) as archive:
                    for pos, member in enumerate(archive.infolist()):
                        if not member.is_dir() and member.filename.lower().endswith('.json'):
                            def read_zip(path=path, pos=pos, member=member):
                                with ZipFile(path) as current:
                                    entry = current.infolist()[pos]
                                    if (entry.filename, entry.CRC) != (member.filename, member.CRC):
                                        raise ValueError('ZIP changed during export')
                                    return current.read(entry)
                            yield relative, f'{member.filename} [entry {pos + 1}]', read_zip
            else:
                if not tar:
                    raise ValueError('RAR member listing requires bsdtar.')
                listed = subprocess.check_output([tar, '-tf', str(path)], stderr=subprocess.PIPE).decode('utf-8')
                for name in listed.splitlines():
                    if name.lower().endswith('.json'):
                        def read_rar(path=path, name=name):
                            return subprocess.check_output([tar, '-xOf', str(path), '--', name],
                                                           stderr=subprocess.PIPE)
                        yield relative, name, read_rar
        except (OSError, ValueError, BadZipFile, subprocess.SubprocessError) as exc:
            yield relative, '', str(exc)


def _storeys(root):
    source = root / 'OpenSees_Complete_Story_Masters_V118.csv'
    if not source.is_file():
        return []
    with source.open(encoding='utf-8-sig', newline='') as stream:
        rows = sorted(csv.DictReader(stream), key=lambda row: int(row['story_number']))
    # The source has cumulative height and elevation. A rise needs a preceding surveyed level.
    prior = None
    result = []
    for row in rows:
        z = float(row['elevation_m'])
        height = float(row['height_m'])
        rise = z - prior if prior is not None else height
        result.append((int(row['story_number']), row['story_name'], int(row['master_node_tag']),
                       round(z, 9), round(height, 9), round(rise, 9), row['elevation_m'], row['height_m']))
        prior = z
    return result


def export_case_review(root, destination, *, rows_per_sheet=200000):
    """Index loose and packaged JSON across a case and write its review sheets atomically.

    Duplicate bytes are indexed once per hash and all source paths are retained.
    Valid JSON values are readable by pointer, with long fragments and large sheets
    split before Excel limits. Live files and unparseable evidence are reported by path.

    [REF docs/source/components/model/case_review_workbook.py.md]
    """
    root = Path(root).resolve(strict=True)
    destination = Path(destination).resolve()
    if not root.is_dir() or destination.suffix.lower() != '.xlsx' or not 1 <= rows_per_sheet <= 1048575:
        raise ValueError('Select a case directory, XLSX destination and valid Excel row limit.')
    book = Workbook(write_only=True)
    overview = _sheet(book, 'Review', ('Item', 'Value'))
    index_sheet = _sheet(book, 'JSON index', ('Export ID', 'SHA-256', 'Status', 'Bytes', 'Source count', 'Detail'))
    source_sheet = _sheet(book, 'JSON source paths', ('Export ID', 'Source path', 'Stage', 'Run', 'Archive member'))
    range_sheet = _sheet(book, 'JSON sheet ranges', ('Export ID', 'Worksheet', 'First row', 'Last row'))

    story_rows = _storeys(root)
    _sheet(book, 'Storeys', ('Storey', 'Name', 'Master node', 'Elevation (m)', 'Height above base (m)',
                            'Rise (m)', 'Source elevation text', 'Source height text'), story_rows)
    walls, slabs, lintels, mesh = _area_rows(root, {row[3]: row[0] for row in story_rows})
    area_headers = ('ETABS area ID', 'Native category', 'Section', 'ETABS material', 'Thickness (m)',
                    'Top storey', 'Bottom Z (m)', 'Top Z (m)', 'Mesh cells', 'Map check', 'Mesh area (m²)')
    _sheet(book, 'Coupling beams', (*area_headers, 'Bay', 'Register storey', 'Plan span (m)',
                                  'Gross depth (m)', 'Plan span / gross depth', 'Engineering review'), lintels)
    _sheet(book, 'Shear walls', (*area_headers, 'Opening lintel bay'), walls)
    _sheet(book, 'Slabs', area_headers, slabs)
    _sheet(book, 'Area mesh', ('ETABS area ID', 'Category', 'Solver element tag', 'Map agrees',
                              'Nodes', 'Area (m²)', 'Bottom Z (m)', 'Top Z (m)'), mesh)

    # Read once per origin and parse the same bytes that were hashed. Live status
    # JSON may legitimately change between files while the solver keeps running.
    exports, unreadable = {}, []
    cards, run_cards = {}, {}
    card_aliases = []
    linear_history, nonlinear_status = [], []
    loose = packed = 0
    data_sheet = None
    row_number, sheet_number, parsed = 0, 0, 0
    for rel, member, read in _case_files(root):
        loose += rel.suffix.lower() == '.json'
        packed += bool(member)
        try:
            if not callable(read):
                raise ValueError(read)
            raw = read()
            digest = hashlib.sha256(raw).hexdigest()
            size = len(raw)
        except (OSError, ValueError, BadZipFile, subprocess.SubprocessError, RuntimeError) as exc:
            unreadable.append((rel, member, str(exc)))
            continue
        if not member and rel.name == 'Research_Wall_Parameters.json':
            if digest in cards:
                card_aliases.append((rel.as_posix(), digest, 'Byte-identical to the draft card with this SHA-256'))
            else:
                cards[digest] = (root / rel, digest)
        if not member and rel.name == 'Research_Material_Assignment_V161.json':
            run_cards.setdefault(digest, (root / rel, digest))
        if digest in exports:
            export = exports[digest]
            export['source_count'] += 1
            _append(source_sheet, (export['id'], rel.as_posix(), *_relative_case(rel), member))
            continue
        export_id = f'J{len(exports) + 1:05}'
        detail, status = '', 'PARSED'
        try:
            payload = json.loads(raw)
        except (ValueError, RecursionError) as exc:
            status, detail = 'UNREADABLE JSON', str(exc)
        else:
            parsed += 1
            if (isinstance(payload, dict) and not member and rel.name.startswith('NBC105_LTH_')
                    and rel.name.endswith('_Case_Summary.json')):
                linear_history.append((export_id, rel.as_posix(), payload.get('duration_s'),
                                       payload.get('full_record_duration_s'), payload.get('steps'),
                                       payload.get('is_truncated_trial'), payload.get('peak_roof_UX_m'),
                                       payload.get('peak_roof_UY_m'), payload.get('peak_story_drift_X'),
                                       payload.get('peak_story_drift_Y')))
            if isinstance(payload, dict) and not member and rel.name == 'Exploratory_Case_Status_V151.json':
                for case in payload.get('cases', ()):
                    nonlinear_status.append((export_id, rel.as_posix(), payload.get('updated_at'), case.get('case'),
                                             case.get('status'), case.get('stage'), case.get('elapsed_s')))
            first = None
            for row in _record_rows(export_id, payload):
                if data_sheet is None or row_number >= rows_per_sheet + 1:
                    if data_sheet is not None:
                        if first is not None:
                            _sheet_range(range_sheet, export_id, data_sheet, first, row_number)
                        data_sheet.auto_filter.ref = f'A1:F{row_number}'
                    sheet_number += 1
                    data_sheet = _sheet(book, f'Data {sheet_number:03}', DATA_HEADERS)
                    row_number, first = 1, None
                row_number += 1
                if first is None:
                    first = row_number
                _append(data_sheet, row)
            if first is not None:
                _sheet_range(range_sheet, export_id, data_sheet, first, row_number)
        exports[digest] = dict(id=export_id, status=status, size=size, source_count=1, detail=detail)
        _append(source_sheet, (export_id, rel.as_posix(), *_relative_case(rel), member))
    if data_sheet is not None:
        data_sheet.auto_filter.ref = f'A1:F{row_number}'
    for position, (name, headers, rows) in enumerate(
        material_review(root, cards.values(), run_cards.values(), card_aliases), 9
    ):
        _sheet(book, name, headers, rows, index=position)
    _sheet(book, 'Linear history cases', ('Export ID', 'Source path', 'Duration (s)', 'Full record (s)',
                                           'Accepted steps', 'Truncated trial', 'Peak roof X (m)',
                                           'Peak roof Y (m)', 'Peak drift X ratio', 'Peak drift Y ratio'),
           linear_history, index=position + 1)
    _sheet(book, 'Exploratory NLTHA status', ('Export ID', 'Source path', 'Updated at', 'Case', 'Status',
                                             'Stage', 'Elapsed wall time (s)'), nonlinear_status, index=position + 2)
    for digest, export in exports.items():
        _append(index_sheet, (export['id'], digest, export['status'], export['size'],
                              export['source_count'], export['detail']))
    for serial, (rel, member, error) in enumerate(unreadable, 1):
        export_id = f'ERROR{serial:05}'
        _append(index_sheet, (export_id, None, 'UNREADABLE FILE', None, 1, error))
        _append(source_sheet, (export_id, rel.as_posix(), *_relative_case(rel), member))
    for sheet, width, count in (
        (index_sheet, 'F', len(exports) + len(unreadable)),
        (source_sheet, 'E', sum(export['source_count'] for export in exports.values()) + len(unreadable))
    ):
        sheet.auto_filter.ref = f'A1:{width}{count + 1}'
    for row in (
        ('Case folder', str(root)), ('Loose JSON paths', loose), ('Archive JSON members', packed),
        ('Distinct SHA-256 hashes', len(exports)),
        ('JSON payloads parsed', parsed), ('Unreadable or unavailable paths/versions', len(exports) - parsed + len(unreadable)),
        ('Shear wall objects', len(walls)), ('Slab objects', len(slabs)), ('Coupling beam candidates', len(lintels)),
        ('Use', 'Find the path in JSON source paths, then locate its Export ID in JSON sheet ranges.'),
        ('Scope', 'Loose JSON, processing sidecars and JSON members of Case ZIP and RAR packages.'),
        ('Precision', 'Use the SHA-256-bound JSON for original bytes. Storey dimensions are rounded for review.'),
        ('Evidence', 'Native role, matched mesh, literature transfer and readiness are recorded independently.'),
    ):
        _append(overview, row)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        staged = Path(temp) / destination.name
        book.save(staged)
        os.replace(staged, destination)
    return destination


class _Number(str):
    """Retain the JSON token even when a number exceeds Excel's precision or range."""


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f'Duplicate object key {key!a}')
        obj[key] = value
    return obj


def _reject_constant(token):
    raise ValueError(f'Nonfinite JSON number {token}')


def _excel_text(value):
    # XML cannot represent some JSON characters, including unpaired surrogates.
    if re.search(r'[\x00-\x1f\ud800-\udfff\ufffe\uffff]', value):
        return json.dumps(value, ensure_ascii=True)
    return value


def _nltha_fields(payload):
    kinds = {bool: 'boolean', str: 'string', type(None): 'null', dict: 'object', list: 'array'}
    for pointer, value in _records(payload, leaves_only=True):
        if isinstance(value, _Number):
            kind, encoded = 'number', str(value)
            # Excel retains at most 15 significant digits. Leave longer values as text.
            numeric = float(value)
            digits = re.split('[eE]', value)[0].replace('.', '').lstrip('-0')
            scalar = numeric if len(digits) <= 15 and 2.23e-308 <= abs(numeric) <= 9.99e307 else encoded
            if not digits:
                scalar = 0
        else:
            kind, encoded = kinds[type(value)], json.dumps(value, ensure_ascii=True)
            scalar = value if isinstance(value, bool) else None
            if isinstance(value, str):
                scalar = _excel_text(value)
        pointer = _excel_text(pointer)
        # Both columns can span rows, including a single unusually long object key.
        if isinstance(scalar, str) and len(scalar) > CELL_CHUNK:
            scalar = None
        for offset in range(0, max(len(pointer), len(encoded)), CELL_CHUNK):
            part = pointer if len(pointer) <= CELL_CHUNK else pointer[offset:offset + CELL_CHUNK]
            yield (part, kind, offset // CELL_CHUNK + 1,
                   scalar if offset == 0 else None, encoded[offset:offset + CELL_CHUNK])


def _nltha_sources(source):
    from components.inputs.export_mirror import require_unlinked_export_path

    if source.is_file() and source.suffix.lower() == '.json':
        return [source]
    if not source.is_dir():
        raise ValueError('Select a JSON file or an NLTHA results directory.')
    paths = []
    for folder, dirs, files in os.walk(source, onerror=_raise_walk_error):
        # The direct solver stages an entire copy of the input model in each run.
        dirs[:] = sorted(d for d in dirs if d.casefold() != 'isolated_model')
        for name in dirs:
            require_unlinked_export_path(Path(folder) / name)
        for name in sorted(files):
            if name.lower().endswith('.json'):
                path = require_unlinked_export_path(Path(folder) / name)
                if not path.is_file():
                    raise ValueError(f'Expected a regular JSON file: {path}')
                paths.append(path)
    if not paths:
        raise ValueError('No loose NLTHA JSON was found.')
    return paths


def _raise_walk_error(error):
    raise error


def export_nltha_review(source, destination, *, rows_per_sheet=200000):
    """Write a new, local debugging workbook for one JSON file or a tree of NLTHA outputs.

    [REF docs/source/components/model/case_review_workbook.py.md]
    [REF RFC 6901 §3] Each leaf uses a JSON Pointer relative to its own document.
    Source bytes, analysis settings, solver status and engineering gates are unchanged.
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_contract import stage_new_report_bundle

    source = require_unlinked_export_path(source)
    destination = Path(destination).expanduser()
    if (destination.suffix.lower() != '.xlsx' or type(rows_per_sheet) is not int
            or not 1 <= rows_per_sheet <= 1048575):
        raise ValueError('Select a new XLSX destination and valid Excel row limit.')
    paths = _nltha_sources(source)
    root = source if source.is_dir() else source.parent
    if len(paths) > 1048575:
        raise ValueError('Too many source paths for Excel. Select a smaller run folder.')

    with stage_new_report_bundle(destination.parent, [destination.name]) as (output, staged):
        book = Workbook(write_only=True)
        index = _sheet(book, 'Sources', ('Export ID', 'Source path', 'First data', 'JSON read',
                                        'Saved status', 'SHA-256', 'Bytes', 'Read error'),
                       column_widths=(14, 57, 16, 22, 45, 68, 14, 65))
        _sheet(book, 'Review guide', ('NLTHA review', 'How to use this workbook'), [
            ('Scope', 'Loose JSON under the selection. Nested isolated_model input copies are excluded.'),
            ('Find a value', 'Follow First data, then filter Export ID and JSON pointer. Continue on later tabs.'),
            ('Debug', 'Filter pointers for status, failed_reason, traceback or stage. Source paths distinguish XY and YX.'),
            ('Pointer', 'The root is blank. Array indices start at 0. Decode ~1 as / and ~0 as ~.'),
            ('Long fields', 'Join JSON fragments in part order. Pointers over 15,000 characters also split into parts.'),
            ('Text', 'A quoted pointer or text preview can contain JSON escapes for XML-incompatible characters.'),
            ('Precision', 'Use the JSON fragment for exact numbers and the SHA-256 for original file identity.'),
            ('Updates', 'Review only. Edit a separate input copy and regenerate. This file cannot update a model.'),
            ('Evidence', 'PARSED describes JSON syntax only. All saved solver and engineering statuses retain their scope.'),
        ], column_widths=(22, 116))
        data = None
        sheet_number = row = 0
        for number, path in enumerate(paths, 1):
            export_id = f'J{number:05}'
            relative = _excel_text(path.relative_to(root).as_posix())
            try:
                raw = path.read_bytes()
            except OSError as exc:
                _append(index, (export_id, relative, None, 'UNREADABLE FILE', None, None, None, exc.strerror))
                continue
            digest = hashlib.sha256(raw).hexdigest()
            try:
                payload = json.loads(raw, object_pairs_hook=_unique_object, parse_constant=_reject_constant,
                                     parse_int=_Number, parse_float=_Number)
            except (ValueError, RecursionError) as exc:
                _append(index, (export_id, relative, None, 'UNREADABLE JSON', None, digest, len(raw),
                                _excel_text(str(exc))[:CELL_CHUNK]))
                continue
            status = payload.get('status') if isinstance(payload, dict) else None
            first = None
            for field in _nltha_fields(payload):
                if data is None or row > rows_per_sheet:
                    if data is not None:
                        data.auto_filter.ref = f'A1:F{row}'
                    sheet_number += 1
                    data = _sheet(book, f'Data {sheet_number:03}', DATA_HEADERS,
                                  column_widths=(14, 60, 14, 9, 40, 68))
                    row = 1
                row += 1
                if first is None:
                    # Excel limits hyperlinks to 65,530 per worksheet.
                    first = _data_link(index, data, row) if number <= 65530 else data.title
                _append(data, (export_id, *field))
            _append(index, (export_id, relative, first, 'PARSED',
                            _excel_text(status)[:CELL_CHUNK] if isinstance(status, str) else None,
                            digest, len(raw), None))
        if data is not None:
            data.auto_filter.ref = f'A1:F{row}'
        index.auto_filter.ref = f'A1:H{len(paths) + 1}'
        book.save(staged / destination.name)
    return output / destination.name


def main():
    """Export from the command line. [REF docs/source/components/model/case_review_workbook.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case_folder', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--nltha', action='store_true',
                        help='Export typed fields from a single JSON file or NLTHA results tree to a new XLSX.')
    args = parser.parse_args()
    export = export_nltha_review if args.nltha else export_case_review
    print(export(args.case_folder, args.destination))


if __name__ == '__main__':
    main()
