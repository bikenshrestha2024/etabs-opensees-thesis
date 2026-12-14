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
from datetime import datetime, timezone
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


def _sheet_range(sheet, export_id, data_sheet, first, last):
    link = WriteOnlyCell(sheet, data_sheet.title)
    link.hyperlink = Hyperlink(ref='A1', location=f"'{data_sheet.title}'!A{first}",
                               display=data_sheet.title)
    link.style = 'Hyperlink'
    _append(sheet, (export_id, link, first, last))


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


def _records(data, path='', level=0):
    """Keep large collections navigable by record and small collections readable in one cell."""
    if isinstance(data, (dict, list)) and data and (level == 0 or len(data) > 30):
        for key, value in _items(data):
            yield from _records(value, _pointer(path, key), level + 1)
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
    if not model_path.is_file():
        return (), (), (), ()
    model = _load(model_path)
    source = _load(source_path) if source_path.is_file() else {'assignments': []}
    tags = _load(map_path) if map_path.is_file() else None
    candidate_list = _load(LINTEL_REGISTER)['objects'] if LINTEL_REGISTER.is_file() else []
    candidates = {row['id']: row for row in candidate_list}
    by_id = defaultdict(list)
    mesh_rows = []
    for index, cell in enumerate(model['shells'], 100001 + len(model['frames'])):
        area_id = str(cell['object'])
        mapped = index in tags.get(f'AREA:{area_id}', ()) if tags is not None else None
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
        if not cells:
            status = 'No assembled shell cells'
        elif tags is None:
            status = 'Saved map unavailable'
        elif len(tags.get(f'AREA:{area_id}', ())) == len(cells) and all(row[2] for row in cells):
            status = 'Matched saved mesh'
        else:
            status = 'Review mapping'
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
                if f'Story{level}' == candidate['story'] and status == 'Matched saved mesh':
                    review = 'Registered opening lintel; verify reinforcement and wall-pier transfer'
                elif f'Story{level}' == candidate['story'] and status == 'Saved map unavailable':
                    review = 'Registered opening lintel; verify run-specific map and reinforcement'
                else:
                    review = 'Review candidate IDs, storey and current mesh match'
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
    exported_at = datetime.now(timezone.utc).isoformat(timespec='seconds')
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
    _sheet(book, 'Area mesh', ('ETABS area ID', 'Category', 'Baseline solver tag', 'Map agrees',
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
        ('Case folder', str(root)), ('Snapshot started (UTC)', exported_at),
        ('Loose JSON paths', loose), ('Archive JSON members', packed),
        ('Distinct SHA-256 hashes', len(exports)),
        ('JSON payloads parsed', parsed), ('Unreadable or unavailable paths/versions', len(exports) - parsed + len(unreadable)),
        ('Shear wall objects', len(walls)), ('Slab objects', len(slabs)), ('Coupling beam candidates', len(lintels)),
        ('Assembled shell cells', len(mesh)),
        ('Area tag basis', 'Baseline assembly order. A blank map check means no saved runtime element map was available.'),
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


def main():
    """Export from the command line. [REF docs/source/components/model/case_review_workbook.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case_folder', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    print(export_case_review(args.case_folder, args.destination))


if __name__ == '__main__':
    main()
