"""Static citation coverage regressions. [REF docs/source/tools/audit_value_citations.py.md]"""
import json

from tools import audit_value_citations as audit


def test_locator_preserves_qualifiers_and_absent_fields():
    row = {"Locator": "Table A1 vs Tables 5-6, Fig. 11(a)", "Rechecked_locator": "Figs. 2-7b, 2-8b",
           "Cited_pages": "04019205-16", "PDF_pages": "", "DOI": "", "Source_title": "Title",
           "Source_authors": "Author"}
    enriched = audit.with_locators(row)
    assert enriched["Table"] == "Table A1 | Tables 5-6"
    assert enriched["Figure"] == "Fig. 11(a) | Figs. 2-7b, 2-8b"
    assert enriched["Locator"] == row["Locator"]
    assert enriched["Cited_pages"] == row["Cited_pages"]
    assert enriched["Unrecorded"] == "DOI, PDF_pages"
    assert audit.with_locators(dict(row, Locator="Eq. (5)", Rechecked_locator=""))["Table"] == ""


def test_literature_candidates_do_not_attach_values_by_number(tmp_path):
    source = tmp_path / "example.json"
    source.write_text(json.dumps({"a/b~c": ["test.key", 1.2], "source": "10.0001/Foo", "same": 1.2}))
    scan = audit.Scanner([{"Key": "test.key", "Source": "L999", "Runtime_module_paths": ""}],
                         {"L999": {"DOI": "10.0001/foo"}})
    rows = scan.scan(source, source.name)
    assert [(r["Location"], r["Kind"], r["Source"], r["Key"]) for r in rows] == [
        ("/a~1b~0c/0", "KEY_TEXT", "L999", "test.key"), ("/source", "DOI", "L999", "")]
    source.write_text('f("test.key.long")\n# [REF L999]\n')
    source = source.rename(tmp_path / "example.py")
    assert [(r["Location"], r["Kind"]) for r in scan.scan(source, source.name)] == [("2", "ID")]


def test_existing_register_and_catalog_cross_checks():
    report = audit.build(["Material_Catalog/PEER_Web_ESFI_Patch.json"])
    assert len(report["values"]) == len(audit.register.vsv.keys())
    assert any(r["Kind"] == "CATALOG_COMPARISON" and r["Location"] == "/fsam/nu"
               for r in report["locations"])
    assert any(r["Check"] == "DIFFERS_DOCUMENTED" for r in report["values"])


def test_malformed_inputs_are_reported(tmp_path):
    (tmp_path / "bad.json").write_text("{")
    (tmp_path / "bad.xlsx").write_bytes(b"broken")
    scanner = audit.Scanner([], {})
    reports, locations = audit.inventory(scanner, tmp_path, ["bad.json", "bad.xlsx"])
    assert not locations
    assert all(r["Status"].startswith("UNREADABLE") for r in reports)


def test_workbook_cell_address_and_lfs_pointer(tmp_path):
    workbook = "excel/historical/Calibration_Steel02/results/Native_Curve_Export/Material_Curve_V151.xlsx"
    report = audit.build([workbook])
    assert any(r["Location"] == "'Parameters and sources'!B17" and r["Kind"] == "DOI"
               and not r["Key"] for r in report["locations"])
    (tmp_path / "absent.xlsx").write_text("version https://git-lfs.github.com/spec/v1\n")
    files, rows = audit.inventory(audit.Scanner([], {}), tmp_path, ["absent.xlsx"])
    assert files[0]["Status"] == "LFS_POINTER"
    assert rows == []
