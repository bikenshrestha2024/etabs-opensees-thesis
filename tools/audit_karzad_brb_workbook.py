"""Read-only audit of Karzad et al. (2022) BRB Data.xlsx.
[REF https://doi.org/10.3390/data7120171; https://doi.org/10.5281/zenodo.6795612]
No raw history is exported; no experimental or native solver pass is inferred.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

from openpyxl import load_workbook

SHEETS = ('Restraining unit details', 'Core bar details', 'Hysteresis Threaded (Th)',
          'Hysteresis Smooth Shaved (Sh)', 'Hysteresis Threaded Notch Th-Nd',
          'Stiffness', 'Energy Dissipation', 'FE model results Threaded (TH) ',
          'Modeling properties')
EXPECTED_SHA256 = 'b7941fcf881fa9b851a9bfe29eddd1a8ed5a13aabfe62a0bd8b7bc96998adbd7'


def numeric(values):
    return all(type(x) in (int, float) and math.isfinite(x) for x in values)


def work(rows):
    # Rows = time, force [kN], actuator stroke [mm], cycle.
    return math.fsum((a[1]+b[1])*.5*(b[2]-a[2]) for a,b in zip(rows,rows[1:]))/1000


def peak_magnitude_comparison(measured_forces, fe_forces):
    """Compare signed force peaks in kN, not aligned histories or qualification.

    [REF L059 Karzad et al. (2022), Fig. 8, p. 9; DOI 10.3390/data7120171]
    The published FE simulation covers one cycle; the measured path covers many.
    Missing compression or tension in either input has no comparable peak.
    """
    measured, fe = tuple(measured_forces), tuple(fe_forces)
    if not measured or not fe or not numeric(measured) or not numeric(fe):
        raise ValueError('Peak comparison requires nonempty finite force histories')
    mlo, mhi, flo, fhi = min(measured), max(measured), min(fe), max(fe)
    return dict(measured_min_kN=mlo, measured_max_kN=mhi,
                fe_min_kN=flo, fe_max_kN=fhi,
                compression_deviation_pct=100*(flo/mlo-1) if mlo < 0 and flo < 0 else None,
                tension_deviation_pct=100*(fhi/mhi-1) if mhi > 0 and fhi > 0 else None,
                comparison_only=True)


def audit(path):
    """Audit every populated cell and source-order history without modifying input."""
    path = Path(path)
    fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
    if fingerprint != EXPECTED_SHA256:
        raise ValueError('Source SHA-256 differs from reviewed workbook; review as a new source')
    formulas = load_workbook(path, read_only=True, data_only=False)
    cached = load_workbook(path, read_only=True, data_only=True)
    inventory, histories, energy, fe = [], {}, [[], [], []], []
    try:
        if tuple(formulas.sheetnames) != SHEETS:
            raise ValueError('Unexpected worksheet inventory')
        for s,v in zip(formulas,cached):
            counts = dict(populated=0, formulas=0, uncached_formulas=0, cached_errors=0)
            for row,vr in zip(s.iter_rows(),v.iter_rows()):
                for c,cv in zip(row,vr):
                    if c.value is None:
                        continue
                    counts['populated'] += 1
                    counts['formulas'] += c.data_type == 'f'
                    counts['uncached_formulas'] += c.data_type == 'f' and cv.value is None
                    counts['cached_errors'] += cv.data_type == 'e'
                vals = tuple(c.value for c in vr)
                if s.title in SHEETS[2:5] and numeric(vals[:4]):
                    histories.setdefault(s.title,[]).append(vals[:4])
                if s.title == SHEETS[6]:
                    for i in range(3):
                        group=vals[i*6:i*6+4]
                        if numeric(group): energy[i].append(group)
                if s.title == SHEETS[7] and numeric(vals[:2]):
                    fe.append(vals[:2])
            inventory.append(dict(sheet=s.title,rows=s.max_row,columns=s.max_column,**counts))
        summary=[]
        for i,name in enumerate(SHEETS[2:5]):
            rows=histories[name]
            ordered=sorted(rows,key=lambda r:r[0])
            t=[r[0] for r in rows];f=[r[1] for r in rows];u=[r[2] for r in rows]
            e=energy[i]
            if len(e)!=len(rows) or any(x[:3]!=(r[3],r[2],r[1]) for x,r in zip(e,rows)):
                raise ValueError('Energy source-copy mismatch: '+name)
            errors=[abs(b[3]-(a[1]*b[2]-b[1]*a[2])) for a,b in zip(e,e[1:])]
            cycles={}
            for r in ordered: cycles.setdefault(int(r[3]),[]).append(r)
            summary.append(dict(sheet=name,samples=len(rows),time_reversals=sum(b<a for a,b in zip(t,t[1:])),
                duplicate_timestamps=len(t)-len(set(t)),source_order_cycle_reversals=sum(b[3]<a[3] for a,b in zip(rows,rows[1:])),
                sorted_cycle_reversals=sum(b[3]<a[3] for a,b in zip(ordered,ordered[1:])),
                force_min_kN=min(f),force_max_kN=max(f),stroke_min_mm=min(u),stroke_max_mm=max(u),
                first_sample=list(rows[0]),last_sample=list(rows[-1]),source_order_work_kNm=work(rows),
                timestamp_sorted_work_kNm=work(ordered),energy_copy_matches=True,
                energy_cross_term_max_error_kNmm=max(errors),
                cycle_work=[dict(cycle=k,samples=len(g),stroke_min_mm=min(r[2] for r in g),
                    stroke_max_mm=max(r[2] for r in g),force_min_kN=min(r[1] for r in g),
                    force_max_kN=max(r[1] for r in g),signed_work_kNm=work(g)) for k,g in cycles.items()]))
        if hashlib.sha256(path.read_bytes()).hexdigest()!=fingerprint:
            raise ValueError('Workbook changed during audit')
        return dict(status='MEASURED_SOURCE_AUDITED_NOT_NATIVE_REPRODUCTION',sha256=fingerprint,
            inventory=inventory,history_summary=summary,fe_summary=dict(samples=len(fe),
                stroke_min_mm=min(r[0] for r in fe),stroke_max_mm=max(r[0] for r in fe),
                force_min_kN=min(r[1] for r in fe),force_max_kN=max(r[1] for r in fe)),
            fe_peak_comparison_full_measured_threaded=peak_magnitude_comparison(
                (r[1] for r in histories[SHEETS[2]]), (r[1] for r in fe)),
            fe_peak_comparison_scope='PUBLISHED_SINGLE_CYCLE_FE_VS_FULL_MEASURED_HISTORY_PEAKS_ONLY',
            measured_coordinate='ACTUATOR_STROKE_NOT_VERIFIED_CORE_DISPLACEMENT',
            experiment_validated=False,valid_for_building=False)
    finally:
        formulas.close();cached.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workbook',type=Path)
    args=parser.parse_args()
    print(json.dumps(audit(args.workbook),indent=2,allow_nan=False))
