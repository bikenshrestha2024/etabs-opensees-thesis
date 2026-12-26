"""Standalone Tcl gravity-tangent recovery.
[REF docs/source/tests/test_portable_tangent_tcl.py.md]
"""
import csv
from pathlib import Path
import struct
import shutil
import subprocess
import sys

import pytest


RUNTIME = Path(__file__).parents[1] / "components/model/portable_linear.tcl"
EXE = Path(sys.prefix) / "native-opensees/04ed155c/bin/OpenSees.exe"


def _run(tmp_path, source):
    exe = str(EXE) if EXE.is_file() else shutil.which("OpenSees")
    if not exe:
        pytest.skip("No native OpenSees Tcl executable")
    script = tmp_path / "Column.tcl"
    script.write_text("source {" + RUNTIME.as_posix() + "}\n" + source, encoding="utf8")
    result = subprocess.run([exe, str(script)], cwd=tmp_path, timeout=30,
                            text=True, capture_output=True, errors="replace")
    assert result.returncode == 0, result.stderr
    return result.stdout + '\n' + result.stderr


def test_one_mode_inertia_matches_signed_shear_after_gravity(tmp_path):
    output = _run(tmp_path, r"""
proc _structure_gravity {{first 0}} {
    wipe
    model basic -ndm 3 -ndf 6
    node 1 0 0 0
    node 2 0 0 4 -mass 1 0 1 0 0 0
    fix 1 1 1 1 1 1 1
    fix 2 0 1 0 1 1 1
    geomTransf [expr {$first ? "Linear" : "PDelta"}] 56 1 0 0
    element elasticBeamColumn 12 1 2 1. 25000000 10000000 .01 .01 .01 56
    geomTransf Linear 57 1 0 0
}
proc gravityLoads {} {
    timeSeries Linear 1
    pattern Plain 1 1 {load 2 0 0 -1000 0 0 0}
}
set supports {1}
set preloadWeight 1000.
set structures {uls _structure_gravity}
set loads {uls gravityLoads}
gravity95 uls
wipeAnalysis
system95 0 1.
set lam [eigen -fullGenLapack 1]
modalProperties -return
set frames [preload95 uls]
responseSpectrumAnalysis 1 -Tn 0. 6. -Sa 1. 1. -mode 1
set raw [eleForce 12]
set corrected [tangent95 [dict get $frames 12] $raw add]
reactions
set node [expr {[nodeReaction 1 1]+$add(1,0)}]
puts "RESULT [lindex $raw 0] [lindex $corrected 0] [lindex $corrected 6] $node"
exit 0
""")
    line = next(line for line in output.splitlines() if line.startswith("RESULT "))
    raw, start, end, support = map(float, line.split()[1:])
    assert raw == pytest.approx(-46875 / (46875 - 250), rel=1e-6)
    assert [start, end, support] == pytest.approx([-1, 1, -1], abs=1e-7)


def test_reject_incompatible_transforms_and_skip_linear_frames(tmp_path):
    output = _run(tmp_path, r"""
set structures {uls incorrect sls linear}
set loads {uls empty sls empty}
set supports {1}
proc empty {} {}
proc linear {} {
    geomTransf Linear 100 1 0 0
    element elasticBeamColumn 100 1 2 1 2 3 4 5 6 100
}
proc incorrect {} {
    geomTransf PDelta 90 1 0 0 -jntOffset 0 0 0 .2 0 0
}
if {[dict size [preload95 sls]] != 0} {error "Linear frame misidentified"}
if {![catch {preload95 uls} message]} {error "Offset was accepted"}
puts "REJECTED $message"
exit 0
""")
    assert "REJECTED Unsupported PDelta transformation" in output


def test_native_chain_reconciles_end_forces_with_cqc_inertia(tmp_path):
    # 75 active DOFs, unequal bending stiffnesses, 25 nonzero gravity forces.
    # Explicit lines exercise the same transformation lookup as exported Tcl.
    model = []
    for n in range(2, 27):
        model.extend([
            f"node {n} 0 0 {3.8 * (n - 1)} -mass 50 50 50 0 0 0",
            f"fix {n} 0 0 0 1 1 1",
            f'geomTransf [expr {{$first ? "Linear" : "PDelta"}}] {n} 1 0 0',
            f"element elasticBeamColumn {n} {n-1} {n} .1254 1000000 400000 .1 .1235 .128 {n}",
        ])
    _run(tmp_path, r"""
proc _structure_gravity {{first 0}} {
    wipe
    model basic -ndm 3 -ndf 6
    node 1 0 0 0
    fix 1 1 1 1 1 1 1
""" + "\n".join(model) + r"""
}
proc gravityLoads {} {
    timeSeries Linear 1
    pattern Plain 1 1 {
        for {set n 2} {$n<=26} {incr n} {load $n 0 0 -8 0 0 0}
    }
}
set supports {1}
set preloadWeight 200.
set structures {uls _structure_gravity}
set loads {uls gravityLoads}
set masters {}
set elevations {}
for {set n 2} {$n<=26} {incr n} {
    lappend masters $n
    lappend elevations [expr {($n-1)*3.8}]
}
set widths {18. 36.}
set driftLimit {uls .025}
spectrum95 uls . {400. 400.}
exit 0
""")
    with (tmp_path / "uls_mrsm.csv").open() as file:
        cases = list(csv.DictReader(file))
    assert len(cases) == 6
    with (tmp_path / "uls_base_balance.csv").open() as file:
        checks = list(csv.DictReader(file))
    assert len(checks) == 6 and all(r["status"] == "MATCH" for r in checks)
    for case in cases:
        axis = "XY".index(case["axis_case"][0])
        stem = "uls_" + case["axis_case"]
        reaction = (tmp_path / (stem + "_supports.csv")).read_text().strip().split(",")
        data = (tmp_path / (stem + "_scaled_elements.bin")).read_bytes()
        shear = struct.unpack("300d", data)
        expected = float(case["scaled_kN"])
        assert [float(reaction[axis + 1]), shear[axis], shear[6 + axis]] == pytest.approx(
            [expected] * 3, rel=1e-6
        )
