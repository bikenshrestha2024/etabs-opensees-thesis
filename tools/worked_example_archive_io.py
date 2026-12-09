"""Shared release verification and diagnostics publication for worked examples.

[REF docs/source/tools/worked_example_archive_io.py.md]
"""
from __future__ import annotations

import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path, PurePosixPath
import shutil

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, create_case_run, record_case_status
from components.inputs.output_layout import export_root_for
from components.shared.file_hashing import sha256_file

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'MANIFEST_V167.json'
CATALOG = 'excel/WORKBOOK_CATALOG.json'


def source_file(relative):
    """Resolve a regular archived file without following links. [REF docs/source/tools/worked_example_archive_io.py.md]"""
    path = require_unlinked_export_path(ROOT / relative)
    if not path.is_file():
        raise FileNotFoundError(f'Expected archived file: {relative}')
    return path


def read_json(relative):
    """Load a release or catalog document. [REF docs/source/tools/worked_example_archive_io.py.md]"""
    return json.loads(source_file(relative).read_bytes())


def verified_bytes(artifact):
    """Check the identified checkout bytes again before parsing. [REF docs/source/tools/worked_example_archive_io.py.md]"""
    data = source_file(artifact['source']).read_bytes()
    if (len(data), sha256(data).hexdigest()) != (artifact['bytes'], artifact['sha256']):
        raise ValueError(f'{artifact["source"]} changed during the audit')
    return data


def release_hash(path, entry):
    """Verify the release checksum and return checkout metadata. [REF docs/source/tools/worked_example_archive_io.py.md]"""
    size, digest = path.stat().st_size, sha256_file(path)
    if (size, digest) == (entry['bytes'], entry['sha256']):
        return size, digest, 'EXACT'
    if path.suffix in {'.xlsx', '.png'}:
        raise ValueError(f'{entry["path"]} does not match {MANIFEST}')

    # Git can check out release text with LF. Compare the release representation
    # without changing the checkout bytes used by the publisher.
    raw_hash, lf_hash, crlf_hash = sha256(), sha256(), sha256()
    raw_size = lf_size = crlf_size = 0
    with path.open('rb') as stream:
        for line in stream:
            lf = line.removesuffix(b'\r\n') + b'\n' if line.endswith(b'\r\n') else line
            crlf = lf.removesuffix(b'\n') + b'\r\n' if lf.endswith(b'\n') else lf
            raw_hash.update(line)
            lf_hash.update(lf)
            crlf_hash.update(crlf)
            raw_size += len(line)
            lf_size += len(lf)
            crlf_size += len(crlf)
    checkout_digest = raw_hash.hexdigest()
    for match, candidate_size, candidate_digest in (
        ('EXACT', raw_size, checkout_digest), ('LF_NORMALIZED', lf_size, lf_hash.hexdigest()),
        ('CRLF_NORMALIZED', crlf_size, crlf_hash.hexdigest()),
    ):
        if (candidate_size, candidate_digest) == (entry['bytes'], entry['sha256']):
            return raw_size, checkout_digest, match
    raise ValueError(f'{entry["path"]} does not match {MANIFEST} after line-ending normalization')


def release_entries(archive):
    """Return the unique manifest records for one archive. [REF docs/source/tools/worked_example_archive_io.py.md]"""
    release = read_json(MANIFEST)
    if release['release'] != 'V167':
        raise ValueError('Expected the V167 release manifest')
    entries = [entry for entry in release['entries'] if entry['path'].startswith(f'{archive}/')]
    paths = {entry['path'] for entry in entries}
    if not entries or len(paths) != len(entries):
        raise ValueError(f'Missing or duplicate {archive} entries in the release manifest')
    return sorted(entries, key=lambda entry: entry['path'])


def verified_artifact(entry, source, layout):
    """Identify both representations of a release artifact. [REF docs/source/tools/worked_example_archive_io.py.md]"""
    size, digest, match = release_hash(source_file(source), entry)
    return dict(source=source, release_path=entry['path'], layout_path=layout, bytes=size, sha256=digest,
                release_match=match, release_bytes=entry['bytes'], release_sha256=entry['sha256'])


def archive_inventory(archive, entries, layout_path, source_overrides=None):
    """Resolve the selected layout against release entries. [REF docs/source/tools/worked_example_archive_io.py.md]"""
    artifacts, layouts = {}, set()
    for entry in entries:
        path = entry['path']
        relative = PurePosixPath(path).relative_to(archive)
        if not relative.parts or '..' in relative.parts or '\\' in path or ':' in path:
            raise ValueError(f'Invalid archived path: {path}')
        layout = layout_path(relative)
        if layout.casefold() in layouts:
            raise ValueError(f'Conflicting case layout path: {layout}')
        layouts.add(layout.casefold())
        source = source_overrides.get(path, path) if source_overrides else path
        artifacts[path] = verified_artifact(entry, source, layout)
    return artifacts


def archive_inventory_with_workbooks(archive, layout_path):
    """Verify release and centralized workbook identities. [REF docs/source/tools/worked_example_archive_io.py.md]"""
    entries = release_entries(archive)
    catalog = [entry for entry in read_json(CATALOG)['workbooks']
               if (entry['legacy_path'] or '').startswith(f'{archive}/')]
    workbooks = {entry['legacy_path']: entry for entry in catalog}
    paths = {entry['path'] for entry in entries}
    if len(catalog) != len(workbooks) or set(workbooks) != {path for path in paths if path.endswith('.xlsx')}:
        raise ValueError(f'{archive} workbook catalog and release paths disagree')

    workbook_sources = {}
    for path, entry in workbooks.items():
        relative = PurePosixPath(path).relative_to(archive)
        source = f'excel/historical/{archive}/{relative.as_posix()}'
        if entry['path'] != source:
            raise ValueError(f'Unexpected workbook catalog location: {path}')
        workbook_sources[path] = source
    artifacts = archive_inventory(archive, entries, layout_path, workbook_sources)
    for path, entry in workbooks.items():
        artifact = artifacts[path]
        if (artifact['bytes'], artifact['sha256']) != (entry['bytes'], entry['sha256']):
            raise ValueError(f'Workbook does not match {CATALOG}: {artifact["source"]}')
    return artifacts, workbooks


def read_csv_rows(data, *, allow_empty=False):
    """Read checked CSV records, with explicit opt-in for empty templates. [REF docs/source/tools/worked_example_archive_io.py.md]"""
    reader = csv.DictReader(StringIO(data.decode('utf-8-sig'), newline=''))
    headers = reader.fieldnames or []
    rows = list(reader)
    if (not headers or any(not name.strip() for name in headers)
            or len(headers) != len(set(headers)) or (not rows and not allow_empty)
            or any(None in row or None in row.values() for row in rows)):
        raise ValueError('Missing or inconsistent CSV fields')
    return rows


def verify_csv_rows(data, expected):
    """Check saved CSV fields against JSON rows. [REF docs/source/tools/worked_example_archive_io.py.md]"""
    rows = read_csv_rows(data)
    expected_rows = [{key: '' if value is None else str(value) for key, value in row.items()} for row in expected]
    if rows != expected_rows:
        raise ValueError('Archived CSV and JSON disagree')
    return len(rows)


def processing_records(artifacts):
    """Reconcile sidecar byte counts. [REF docs/source/tools/worked_example_archive_io.py.md]"""
    records = []
    for path, sidecar in artifacts.items():
        if not path.endswith('.processing.json'):
            continue
        target = path.removesuffix('.processing.json')
        saved = json.loads(verified_bytes(sidecar))
        if target not in artifacts or saved['artifact'] != PurePosixPath(target).name:
            raise ValueError(f'Invalid processing record target: {path}')
        artifact = artifacts[target]
        sizes = {'reported_bytes': saved['size_bytes'], 'release_bytes': artifact['release_bytes'],
                 'checkout_bytes': artifact['bytes']}
        if sizes['reported_bytes'] == sizes['checkout_bytes']:
            match = 'CHECKOUT'
        elif sizes['reported_bytes'] == sizes['release_bytes']:
            match = 'RELEASE_LINE_ENDINGS'
        else:
            match = 'MISMATCH'
        records.append(dict(sidecar=sidecar['layout_path'], artifact=artifact['layout_path'],
                            archived_status=saved['status'], size_match=match, **sizes))
    return records


def publish_archive(output_root, report, *, case, report_name, archive_roots, copy_artifacts):
    """Publish a fresh source-only case. [REF docs/source/tools/worked_example_archive_io.py.md]"""
    owner = require_unlinked_export_path(output_root)
    actual_owner = export_root_for(owner)
    if not owner.is_dir():
        raise NotADirectoryError(str(owner))
    for archive_path in archive_roots:
        archive = ROOT / archive_path
        if owner.is_relative_to(archive) or actual_owner.is_relative_to(archive):
            raise ValueError(f'Choose an output owner outside {archive.name}')
    run = create_case_run(owner, 'SOFTWARE_DIAGNOSTICS', case, state='SOURCE_ONLY')
    try:
        if copy_artifacts:
            published = []
            for artifact in report['artifacts']:
                source = source_file(artifact['source'])
                target = require_unlinked_export_path(run / artifact['layout_path'])
                target.parent.mkdir(parents=True, exist_ok=True)
                with source.open('rb') as original, target.open('xb') as output:
                    shutil.copyfileobj(original, output, length=1024 * 1024)
                if (target.stat().st_size, sha256_file(target)) != (artifact['bytes'], artifact['sha256']):
                    target.unlink()
                    raise ValueError(f'{artifact["source"]} changed during publication')
                published.append(dict(artifact, published_path=artifact['layout_path']))
            report = dict(report, publication='FULL_COPY', artifacts=published)
        atomic_json(run / '02_RESULTS' / report_name, report)
    except (OSError, ValueError):
        record_case_status(run, 'FAILED', message=f'Could not publish {report_name}.')
        raise
    record_case_status(run, 'PREFLIGHT_ONLY_NO_SOLVER_RUN', message=f'Historical evidence. See 02_RESULTS/{report_name}.')
    return run
