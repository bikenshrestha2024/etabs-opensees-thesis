"""Compare the corrected library with the corrected C++ source, compiled on its own. See compare_source_build.py.md."""

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

from components.nonlinear_time_history import concretecm_correction as cc

SOURCE_SHA256 = "ed555836ed90aa49af5d8fc9c0089bfd280e24e530c741a85df0ba594d3dcabe"
STUB = """
extern "C" double pow(double,double); extern "C" double log10(double); extern "C" double exp(double);
#define fabs __builtin_fabs
#define fmin(a,b) (((a)<(b))?(a):(b))
#define fmax(a,b) (((a)>(b))?(a):(b))
#define MAT_TAG_ConcreteCM 1
extern "C" int _fltused = 0;
class Vector{}; class Channel; class FEM_ObjectBroker; class Response; class Information; class OPS_Stream; class Matrix;
class UniaxialMaterial{public: UniaxialMaterial(int,int){}};
"""
API = """
static double room[400];
inline void *operator new(unsigned long long, void *p) noexcept {return p;}
extern "C" __declspec(dllexport) void run(const double *c,const double *e,int n,double *out,double left_over){
 for(int k=0;k<400;k++) room[k]=left_over;
 ConcreteCM *m=new(room) ConcreteCM(1,c[0],c[1],c[2],c[3],c[4],c[5],c[6],c[7],c[8]); m->revertToStart();
 for(int k=0;k<n;k++){m->setTrialStrain(e[k]);out[2*k]=m->getStress();out[2*k+1]=m->getTangent();m->commitState();}
}
extern "C" int entry(void*,unsigned,void*){return 1;}
"""


def corrected_source(text):
    """Apply the two proposed diffs."""
    lines = text.split("\n")
    end = next(k for k, line in enumerate(lines) if line.startswith("\tvoid ConcreteCM::fcEturf")) - 2
    if lines[end] != "\t}":
        raise ValueError("The end of RAf is not where it was expected.")
    lines.insert(end, "\t\tif (R<0.0)\tA=1.0e300;")
    out, places = [], 0
    for k, line in enumerate(lines):
        out.append(line)
        if "fcEturf(Tea,esi,fi,esf,ff,Ei,Ef,A,R);" in line and "esi=Ter;" in lines[k + 2]:
            out += ["fca=fc;", "Eta=Et;"]
            places += 1
    if places != 2:
        raise ValueError(f"Expected two Rule 12 places, found {places}.")
    return "\n".join(out)


def build(text, header, tools, folder, name):
    """Compile only the material rules. Nothing is installed."""
    head = header[header.index("class ConcreteCM"):header.rindex("#endif")]
    head = head.replace("private:", "public:").replace("Vector getInputParameters(void);", "")
    rules = text[text.index("// Constructor for optional gradual"):text.index("\tUniaxialMaterial* ConcreteCM::getCopy")]
    (folder / f"{name}.cpp").write_text(STUB + head + rules + API, encoding="utf-8")
    (folder / "runtime.def").write_text("LIBRARY ucrtbase.dll\nEXPORTS\npow\nlog10\nexp\n", encoding="ascii")
    link = [str(tools / "lld.exe"), "-flavor", "link"]
    for command in ([*link, "-lib", "-def:runtime.def", "-out:runtime.lib", "-machine:x64"],
                    [str(tools / "clang.exe"), "-target", "x86_64-pc-windows-msvc", "-O2", "-ffp-contract=off", "-fno-exceptions",
                     "-w", "-ffreestanding", "-c", f"{name}.cpp", "-o", f"{name}.obj"],
                    [*link, "-dll", "-entry:entry", "-nodefaultlib", f"-out:{name}.dll", f"{name}.obj", "runtime.lib"]):
        subprocess.run(command, cwd=folder, check=True)
    return ctypes.CDLL(str(folder / f"{name}.dll"))


def strain_path(seed, steps=600):
    """Sum of five sine waves with random size, phase and offset."""
    rng, x = np.random.default_rng(seed), np.linspace(0, 1, steps)
    size = 10 ** rng.uniform(-4.5, -2.4)
    mean = -10 ** rng.uniform(-4.5, -3) + rng.uniform(0, 1) * size * 0.5
    return mean * np.minimum(1, x * 20) + sum(
        size * rng.uniform(0.05, 1) * np.sin(2 * np.pi * (f * x + rng.uniform())) * np.minimum(1, x * 8) / 2
        for f in (3, 7, 18, 45, 110))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="ConcreteCM.cpp, with ConcreteCM.h beside it")
    parser.add_argument("tools", type=Path, help="folder with clang.exe and lld.exe")
    parser.add_argument("--paths", type=int, default=1000)
    parser.add_argument("--original", action="store_true", help="compare the uncorrected pair instead")
    args = parser.parse_args()
    text = args.source.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(text).hexdigest() != SOURCE_SHA256:
        raise SystemExit("This is not the pinned ConcreteCM.cpp.")
    text = text.decode("utf-8")
    header = args.source.with_suffix(".h").read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    import openseespy.opensees as ops

    status = cc.prepare(ops, "OFF" if args.original else "REQUIRED")["status"]
    pointer = ctypes.POINTER(ctypes.c_double)
    card, worst, differ, memory = np.array(cc.CARD), [0.0, 0.0], 0, 0
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        native = build(text if args.original else corrected_source(text), header, args.tools, Path(folder), "material")
        for seed in range(args.paths):
            strain = np.ascontiguousarray(strain_path(seed), float)
            runs = [np.zeros((len(strain), 2)) for _ in range(3)]
            for out, left_over in zip(runs, (0.0, 50.0, 1e52)):
                native.run(card.ctypes.data_as(pointer), strain.ctypes.data_as(pointer), len(strain),
                           out.ctypes.data_as(pointer), ctypes.c_double(left_over))
            memory += not all(np.array_equal(runs[0], other, equal_nan=True) for other in runs[1:])
            ops.wipe()
            ops.uniaxialMaterial("ConcreteCM", 1, *cc.CARD)
            ops.testUniaxialMaterial(1)
            library = np.empty_like(runs[0])
            for k, value in enumerate(strain):
                ops.setStrain(float(value))
                library[k] = ops.getStress(), ops.getTangent()
            gap = np.abs(library - runs[0]).max(0) / (-card[0], card[2])
            differ += not (gap < 1e-8).all()
            worst = np.fmax(worst, gap).tolist()
        ops.wipe()
    print(json.dumps(dict(library=status, paths=args.paths, steps=args.paths * 600, paths_that_differ=differ,
                          largest_stress_gap_over_strength=worst[0], largest_tangent_gap_over_modulus=worst[1],
                          source_paths_that_depend_on_left_over_memory=memory), indent=1))
    return int(differ > 0 or memory > 0)


if __name__ == "__main__":
    sys.exit(main())
