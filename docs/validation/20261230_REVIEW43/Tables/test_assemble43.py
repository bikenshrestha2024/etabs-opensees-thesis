"""Offline M4 fixture. Redirect only the merge target to a temporary subfolder here."""
from pathlib import Path
import tempfile
from unittest.mock import patch
import assemble43 as tables
import merge


def test():
    source=merge.files
    assert Path(merge.__file__).resolve()==tables.ACQ/"merge.py"
    with tempfile.TemporaryDirectory(dir=tables.HERE) as temp:
        fixture=Path(temp)/"Fixture"
        inputs=["M4_XY"]
        if (tables.ACQ/"M3_XY/Evidence.csv").is_file():
            inputs.append("M3_XY")
        def in_tables(parent,name):
            if name=="Fixture":
                assert fixture.resolve().parent.parent==tables.HERE
                return fixture
            assert name in inputs
            return source(parent,name)
        with patch.object(merge,"files",in_tables):
            merge.merge(tables.PRIOR,"Fixture",inputs,False)
        result=tables.build(fixture,release=False)
        assert result["IFC.csv"]==(tables.PRIOR/"IFC.csv").read_bytes()
        assert result["Sizing.csv"].startswith((tables.PRIOR/"Sizing.csv").read_bytes())
        assert result["KocaeliDelta.csv"]==(fixture/"CaseStoreys.csv").read_bytes()
        assert len(result["Impact.csv"].splitlines())==555+(24 if len(inputs)==2 else 0)
        assert result["Sizing.csv"].count(b"REVIEW_43/ReviewChecks.csv #")==32+(31 if len(inputs)==2 else 0)
        if not (fixture/"Receipts.csv").exists():
            try:
                tables.build(fixture)
            except FileNotFoundError as exc:
                assert Path(exc.filename)==fixture/"Receipts.csv"
            else:
                raise AssertionError("Missing releases should stop a publication build")
        with (fixture/"NewChecks.csv").open("ab") as fp:
            fp.write((fixture/"NewChecks.csv").read_bytes().splitlines()[-1]+b"\n")
        try:
            tables.build(fixture,release=False)
        except AssertionError:
            pass
        else:
            raise AssertionError("Duplicate fixture accepted")
    print("Offline fixture passed. No prior issue or acquisition changed.")


if __name__=="__main__":
    test()
