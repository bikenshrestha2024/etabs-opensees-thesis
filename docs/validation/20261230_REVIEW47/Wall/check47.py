"""Verify the published independent M5 wall extracts in place without solver files."""
import csv
import hashlib
import math
from pathlib import Path

if not __debug__:
    raise ValueError("Enable assertions")

HERE = Path(__file__).resolve().parent
HASHES = {
    "A/WallLines.csv": "caf49f00fd749cc50c281521c8fc8ddd9d3133b7cb341dd54a0e229fe302a805",
    "B/WallLines.csv": "855223d4fe67bb96d53ece7c5b9252218c14d750e48c3a598f326ba8c078d165",
    "A/Sources.csv": "093a5ffbf02a05bdab8dc7baa4f0314ba0d535e83d6766e5460a8a92a3a8e5a8",
    "B/Sources.csv": "addf2ef3c36f66adb8212e7f5d91ab128f7bea75af819b4b1fae96a57d39ef90",
    "Compare.csv": "75c9bd119ada0674aeb2a354794f2a72b4975b0d7c06a53c5b5e2499be49861c",
}

def read(name):
    raw=(HERE/name).read_bytes().replace(b"\r\n",b"\n")
    assert hashlib.sha256(raw).hexdigest()==HASHES[name], name
    return list(csv.DictReader(raw.decode().splitlines()))

def main():
    peaks=read("Compare.csv")
    assert len(peaks)==36
    for k in "AB":
        walls=read(k+"/WallLines.csv")
        sources=read(k+"/Sources.csv")
        assert len(sources)==6 and len(walls)==450
        assert len({(r["storey"],r["line"],r["cut"])for r in walls})==450
        assert len({r["model_sha256"] for r in sources})==1
        for r in sources:
            assert r["variant"]==k and float(r["mass_percent"])>=90 and float(r["force_scale"])>=1
        for r in walls:
            assert r["variant"]==k and r["scope"]=="MRSM_INDEPENDENT_NONCONCURRENT"
            assert int(r["plate_mm"])==(55 if int(r["storey"])<=5 else 36)
            assert math.isclose(float(r["gross_m2"]),float(r["net_RC_m2"])+float(r["steel_m2"]))
        for p in peaks:
            if p["variant"]!=k:
                continue
            group=p["group"]
            rows=[r for r in walls if group=="All" or (group=="S13" and r["storey"]=="13") or
                  group==f'{r["line"]} S{r["storey"]} {r["cut"]}']
            peak=max(rows,key=lambda r: float(r[p["action"]]))
            assert peak[p["action"]]==p["magnitude"] and peak[p["action"]+"_case"]==p["case"]
            assert all(peak[key]==p[key] for key in ("storey","cut","line"))
            assert math.isclose(100*(float(p["magnitude"])/float(p["L5R40_group_peak"])-1),float(p["change_pct"]))
    print("Verified 900 wall cuts, 12 independent cases, 36 comparisons.")

if __name__=="__main__":
    main()
