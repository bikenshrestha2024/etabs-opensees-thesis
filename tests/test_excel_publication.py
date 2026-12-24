"""Byte preservation, portable registry, launcher and historical compatibility."""
from pathlib import Path
import hashlib
import json
import os
import runpy
import re
import subprocess
from unittest.mock import patch
import pytest
from tools.restore_legacy_excel_paths import restore_legacy_workbooks
from components.inputs.project_workbooks import copy_project_workbooks,registered_project_source

ROOT=Path(__file__).resolve().parents[1]


def test_all_distributed_workbooks_are_catalogued_under_excel():
    from tools.audit_excel_catalog import audit_catalog

    entries=json.loads((ROOT/'excel/WORKBOOK_CATALOG.json').read_text())['workbooks']
    assert len(entries)==69
    actual=set(subprocess.check_output(['git','ls-files','*.xlsx','*.xlsm','*.xls','*.xlsb'],cwd=ROOT,text=True).splitlines())
    reports={p for p in actual if p.startswith('REPORTS/')}        # listed in REPORTS/INDEX.csv, see test_report_folder.py
    assert actual-reports=={e['path'] for e in entries}
    report = audit_catalog(ROOT)
    assert report['issues'] == []
    assert report['summary']['verified_payloads'] + report['summary']['lfs_pointer_only'] == len(entries)


def test_damper_screen_is_separate_from_project_demands_and_private_tags():
    """[REF excel/verification/damper_design/README.md] Check cached examples and public inputs."""
    import math
    from openpyxl import load_workbook

    path = ROOT / "excel/verification/damper_design/Taylor_FVD_Design.xlsx"
    book = load_workbook(path, data_only=True, read_only=True)
    try:
        for sheet in book:
            assert not any(cell.data_type == "e" for row in sheet for cell in row)
        assert [book["Review"][f"B{r}"].value for r in range(6, 11)] == [8, 12, 8, 12, 40]
        assert all(cell.value is None for row in book["Locations"]["G5:H44"] for cell in row)
        sizing = book["Sizing"]
        assert all(cell.value is None for row in sizing["C6:F17"] for cell in row)
        assert sizing["G22"].value == 2378
        assert sizing["G29"].value == 17170
        assert sizing["G26"].value == pytest.approx(2378 * 1.15 * 0.30**0.4)
        assert sizing["G35"].value == pytest.approx(94 / 125)
        kd = 3000 * 4.4482216152605 / 0.0254
        assert sizing["G38"].value == pytest.approx(1 / (1 / kd + 1 / 360000))
        assert book["Walls"]["D36"].value == "REVISE steel"
        assert book["Walls"]["D40"].value == 800
        assert book["Coupling"]["D22"].value == pytest.approx(
            650000 / (1.74 * 500 * math.sin(math.radians(35))))
    finally:
        book.close()


def test_excel_index_and_approved_sources_agree_with_catalog():
    folder = ROOT / 'excel'
    entries = json.loads((folder / 'WORKBOOK_CATALOG.json').read_text(encoding='utf-8'))['workbooks']
    catalog = {entry['path'].removeprefix('excel/'): entry for entry in entries}
    lines = (folder / 'INDEX.md').read_text(encoding='utf-8').splitlines()
    rows = [re.fullmatch(r'\| \[(.+)\]\(<(.+)>\) \| ([\d.]+) \| `([a-f0-9]+)` \| (\w+) \|', line)
            for line in lines if line.startswith('| [')]
    assert all(rows)
    assert sorted(row[2] for row in rows) == sorted(catalog)
    for row in rows:
        label, path, size, hash_prefix, kind = row.groups()
        entry = catalog[path]
        assert label == path
        assert size == f"{entry['bytes'] / 2**20:.3f}"
        assert hash_prefix == entry['sha256'][:12]
        assert kind == entry['kind']

    registry = json.loads((folder / 'SOURCE_REGISTRY.json').read_text(encoding='utf-8'))
    for source in registry['sources'].values():
        entry = catalog[source['path']]
        assert source['path'].startswith('source/')
        assert entry['sha256'] == source['sha256']


def catalog_audit_fixture(root):
    from openpyxl import Workbook

    source = root / 'excel/source'
    source.mkdir(parents=True)
    actual = source / 'actual.xlsx'
    payload = Workbook()
    payload.active['A1'] = '=1+1'
    payload.save(actual)
    actual_hash = hashlib.sha256(actual.read_bytes()).hexdigest()
    pointer_hash = 'a' * 64
    pointer = source / 'large.xlsx'
    pointer.write_text(f'version https://git-lfs.github.com/spec/v1\noid sha256:{pointer_hash}\nsize 530000000\n')
    rows = [dict(path='excel/source/actual.xlsx', kind='USER_SUPPLIED_SOURCE',
                 sha256=actual_hash, bytes=actual.stat().st_size),
            dict(path='excel/source/large.xlsx', kind='USER_SUPPLIED_SOURCE',
                 sha256=pointer_hash, bytes=530000000)]
    (source.parent / 'WORKBOOK_CATALOG.json').write_text(json.dumps({
        'schema': 'workbook-catalog-v1', 'workbooks': rows,
    }))
    registry = dict(schema='project-sources-v1', source_edb_sha256='b' * 64, sources={
        'etabs_assignment': dict(path='source/actual.xlsx', sha256=actual_hash),
        'etabs_full_table': dict(path='source/large.xlsx', sha256=pointer_hash),
    })
    (source.parent / 'SOURCE_REGISTRY.json').write_text(json.dumps(registry))
    return actual, pointer, registry


def test_catalog_audit_separates_bytes_and_lfs_pointer_and_publishes(tmp_path, capsys):
    from openpyxl import load_workbook
    from tools.audit_excel_catalog import main
    from tools.audit_output_layout import audit_run_layout

    actual, pointer, _ = catalog_audit_fixture(tmp_path)
    before = [path.read_bytes() for path in (actual, pointer)]
    owner = tmp_path / 'workspace'
    owner.mkdir()
    args = ['--repo', str(tmp_path), '--output-root', str(owner), '--validate-files']
    assert main(args) == 2
    report = json.loads(capsys.readouterr().out)
    run = Path(report['managed_run'])
    assert run.parent == owner / '09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/EXCEL_CATALOG_AUDIT'
    assert audit_run_layout(run)['ok']
    assert report['issues'] == []
    assert [row['status'] for row in report['workbooks']] == ['SHA256_VERIFIED', 'LFS_POINTER_ONLY']
    assert report['workbooks'][0]['excel_formula_inventory']['missing_cached_formula_values'] == 1
    assert 'excel_formula_inventory' not in report['workbooks'][1]
    assert report == json.loads((run / '02_RESULTS/Workbook_Catalog_Audit.json').read_bytes())
    workbook = load_workbook(run / '03_EXCEL/Workbook_Catalog_Audit.xlsx', read_only=True)
    try:
        assert [(row[0], row[2]) for row in list(workbook['Workbooks'].values)[1:]] == [
            (row['path'], row['status']) for row in report['workbooks']]
    finally:
        workbook.close()
    assert [path.read_bytes() for path in (actual, pointer)] == before


def test_catalog_audit_flags_corrupt_payloads_unlisted_files_and_registry_drift(tmp_path, capsys):
    from tools.audit_excel_catalog import main

    actual, pointer, registry = catalog_audit_fixture(tmp_path)
    actual.write_bytes(b'changed workbook')
    pointer.write_text(pointer.read_text().replace('530000000', '530000001'))
    (actual.parent / 'unexpected.xlsx').write_bytes(b'file absent from the catalog')
    registry['sources']['etabs_assignment']['sha256'] = 'c' * 64
    (actual.parent.parent / 'SOURCE_REGISTRY.json').write_text(json.dumps(registry))
    assert main(['--repo', str(tmp_path)]) == 1
    report = json.loads(capsys.readouterr().out)
    assert {issue['code'] for issue in report['issues']} == {
        'PAYLOAD_SIZE_MISMATCH', 'LFS_POINTER_MISMATCH', 'UNCATALOGUED_WORKBOOK', 'REGISTRY_CATALOG_MISMATCH',
    }
    assert report['summary']['verified_payloads'] == 0


def test_catalog_audit_refuses_publication_inside_its_source_tree(tmp_path, capsys):
    from tools.audit_excel_catalog import main

    actual, _, _ = catalog_audit_fixture(tmp_path)
    with pytest.raises(SystemExit) as exc:
        main(['--repo', str(tmp_path), '--output-root', str(actual.parent)])
    assert exc.value.code == 1
    assert 'outside the audited excel directory' in capsys.readouterr().err
    assert not (actual.parent / '09_SOFTWARE_DIAGNOSTICS').exists()


def test_main_launcher_publication_has_single_entry_and_archive():
    from tools.audit_active_repository import CANONICAL
    assert CANONICAL[1] == "01_MAIN_GUI.py"
    for name in ("01_MAIN_GUI.py",):
        assert (ROOT / name).is_file()
    for name in ("01.py", "01_WORKFLOW_START.py",
                 "01_START_ETABS_TO_OPENSEES.py", "RUN_ETABS_TO_OPENSEES.py"):
        assert (ROOT / "archive" / "launchers" / name).is_file()
    for name in ("01.py", "01_WORKFLOW_START.py", "01_START_ETABS_TO_OPENSEES.py", "RUN_ETABS_TO_OPENSEES.py"):
        assert not (ROOT / name).exists()


def test_restore_is_planned_then_byte_exact_and_never_overwrites(tmp_path):
    folder=tmp_path/'excel';folder.mkdir();source=folder/'example.xlsx';source.write_bytes(b'original synthetic fixture')
    catalog={'workbooks':[{'path':'excel/example.xlsx','legacy_path':'old/example.xlsx','sha256':hashlib.sha256(source.read_bytes()).hexdigest()}]}
    (folder/'WORKBOOK_CATALOG.json').write_text(json.dumps(catalog))
    assert restore_legacy_workbooks(tmp_path)[0]['status']=='PLANNED'
    assert not (tmp_path/'old').exists()
    assert restore_legacy_workbooks(tmp_path,apply=True)[0]['status']=='RESTORED'
    assert (tmp_path/'old/example.xlsx').read_bytes()==source.read_bytes()
    (tmp_path/'old/example.xlsx').write_bytes(b'other research output')
    with pytest.raises(ValueError,match='Refusing to overwrite'):
        restore_legacy_workbooks(tmp_path,apply=True)


def workbook_restore_fixture(root, names):
    folder = root / 'excel'
    folder.mkdir()
    entries = []
    for name in names:
        source = folder / name
        source.write_bytes(b'original synthetic workbook ' + name.encode())
        entries.append({'path': f'excel/{name}', 'legacy_path': f'old/{name}',
                        'sha256': hashlib.sha256(source.read_bytes()).hexdigest()})
    (folder / 'WORKBOOK_CATALOG.json').write_text(json.dumps({'workbooks': entries}), encoding='utf-8')


@pytest.mark.parametrize('obstruction', ['workbook', 'ancestor'])
def test_restore_checks_later_conflicts_before_writing(tmp_path, obstruction):
    workbook_restore_fixture(tmp_path, ['first.xlsx', 'second.xlsx'])
    old = tmp_path / 'old'
    old.mkdir()
    conflict = old / 'second.xlsx'
    if obstruction == 'ancestor':
        catalog_path = tmp_path / 'excel/WORKBOOK_CATALOG.json'
        catalog = json.loads(catalog_path.read_text(encoding='utf-8'))
        catalog['workbooks'][1]['legacy_path'] = 'old/second.xlsx/nested.xlsx'
        catalog_path.write_text(json.dumps(catalog), encoding='utf-8')
    conflict.write_bytes(b'other research output')

    error = ValueError if obstruction == 'workbook' else NotADirectoryError
    with pytest.raises(error):
        restore_legacy_workbooks(tmp_path, apply=True)

    assert not (old / 'first.xlsx').exists()
    assert conflict.read_bytes() == b'other research output'


def test_interrupted_restore_leaves_no_partial_workbook_and_can_retry(tmp_path):
    workbook_restore_fixture(tmp_path, ['example.xlsx'])
    target = tmp_path / 'old/example.xlsx'

    def interrupted_copy(source, destination):
        Path(destination).write_bytes(b'partial')
        raise OSError('copy interrupted')

    with patch('tools.restore_legacy_excel_paths.shutil.copy2', side_effect=interrupted_copy):
        with pytest.raises(OSError, match='copy interrupted'):
            restore_legacy_workbooks(tmp_path, apply=True)

    assert list(target.parent.iterdir()) == []
    assert restore_legacy_workbooks(tmp_path, apply=True)[0]['status'] == 'RESTORED'
    assert restore_legacy_workbooks(tmp_path, apply=True)[0]['status'] == 'ALREADY_IDENTICAL'


@pytest.mark.parametrize('concurrent_bytes', [b'different', b'original synthetic workbook example.xlsx'])
def test_restore_respects_destination_created_during_copy(tmp_path, concurrent_bytes):
    from tools import restore_legacy_excel_paths as restore_tool

    workbook_restore_fixture(tmp_path, ['example.xlsx'])
    target = tmp_path / 'old/example.xlsx'
    real_copy = restore_tool.shutil.copy2

    def concurrent_copy(source, staged):
        real_copy(source, staged)
        target.write_bytes(concurrent_bytes)

    with patch.object(restore_tool.shutil, 'copy2', side_effect=concurrent_copy):
        if concurrent_bytes == b'different':
            with pytest.raises(ValueError, match='Refusing to overwrite'):
                restore_legacy_workbooks(tmp_path, apply=True)
        else:
            assert restore_legacy_workbooks(tmp_path, apply=True)[0]['status'] == 'ALREADY_IDENTICAL'
    assert target.read_bytes() == concurrent_bytes
    assert list(target.parent.iterdir()) == [target]


def test_restore_refuses_target_aliased_to_catalogued_workbook(tmp_path):
    workbook_restore_fixture(tmp_path, ['example.xlsx'])
    target = tmp_path / 'old/example.xlsx'
    target.parent.mkdir()
    try:
        os.link(tmp_path / 'excel/example.xlsx', target)
    except OSError as exc:
        pytest.skip(f'Hard links unavailable: {exc}')
    with pytest.raises(ValueError, match='aliased workbook'):
        restore_legacy_workbooks(tmp_path, apply=True)


def test_export_copies_only_small_established_calculators(tmp_path):
    from components.inputs.project_workbooks import CALCULATOR
    source=tmp_path/'runtime';books=source/'excel/source';books.mkdir(parents=True)
    (books/CALCULATOR).write_bytes(b'synthetic calculator')
    (books/'full_table.xlsx').write_bytes(b'should not be copied')
    export=tmp_path/'export';export.mkdir()
    copied=copy_project_workbooks(source,export)
    assert [Path(p).name for p in copied]==[CALCULATOR]
    assert not (export/'excel/source/full_table.xlsx').exists()


def test_relative_registry_paths_and_lfs_pointer_feedback(tmp_path,monkeypatch):
    edb=tmp_path/'model.EDB';edb.write_bytes(b'synthetic model')
    (tmp_path/'OpenSees_Element_Connectivity.json').write_text(json.dumps({'source_edb':str(edb)}))
    source=tmp_path/'input.xlsx';source.write_bytes(b'synthetic workbook')
    registry=tmp_path/'custom.json'
    registry.write_text(json.dumps({'source_edb_sha256':hashlib.sha256(edb.read_bytes()).hexdigest(),
        'sources':{'etabs_full_table':{'path':'input.xlsx','sha256':hashlib.sha256(source.read_bytes()).hexdigest()}}}))
    monkeypatch.setenv('OPENSEES_PROJECT_SOURCES',str(registry))
    assert registered_project_source(tmp_path,'etabs_full_table')==str(source.resolve())
    source.write_text('version https://git-lfs.github.com/spec/v1\noid sha256:abcd\nsize 100\n')
    with pytest.raises(ValueError,match='git lfs pull'):
        registered_project_source(tmp_path,'etabs_full_table')
