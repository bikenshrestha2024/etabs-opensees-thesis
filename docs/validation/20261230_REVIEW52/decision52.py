"""Prepare the Review 52 decision tables from existing results only.
[REF docs/source/docs/validation/20261230_REVIEW52/decision52.py.md]
"""
import shutil

from sizing52 import DEST, OUT, REPORTS, read, rows, save, sha


def build():
    if not __debug__:
        raise RuntimeError('Keep checks enabled')
    for p in (OUT/'Study52/Checks').iterdir():
        if p.suffix not in ('.csv','.json'):
            continue
        file = DEST/p.name
        if file.exists():
            assert sha(file) == sha(p)
        else:
            shutil.copyfile(p,file)
    def get(name):
        return rows(DEST/(name+'.csv'))
    old = rows(REPORTS/'REVIEW_45/ReviewChecks.csv')
    old = [r for r in old if r['method']=='NLTHA']
    assert len(old)==1573 and len({r['run'] for r in old})==48
    peaks=[]
    for member,role,key in sorted({(r['member'],r['role'],r['check'])for r in old if r['ratio']}):
        vs=[r for r in old if (r['member'],r['role'],r['check'])==(member,role,key) and r['ratio']]
        peak=max(vs,key=lambda r:float(r['ratio']))
        peaks.append(dict(family=member,role=role,check=key,entries=len(vs),
                          above=sum(float(r['ratio'])>1 for r in vs),peak=peak['ratio'],layout=peak['layout'],
                          motion=peak['earthquake']+' '+peak['direction'],storey=peak['storey'],
                          object=peak['object'],source_run=peak['run']))
    assert sum(p['above'] for p in peaks if p['role']=='Screen')==1
    save('P36Peaks52',peaks)
    paired=[]
    for axis,source in [('XY','TAPER17_REVIEW_28/AxialPair.csv'),('YX','REVIEW_44/AxialPairYX.csv')]:
        for item in rows(REPORTS/source):
            if item['metric'] in ('Edge drift X','Edge drift Y','Base shear Y','Pier shear screen',
                                   'Plate global reference','Brace axial |N|','FVD force','FVD travel','FVD terminal work'):
                paired.append(dict(axis=axis,**item))
    assert len(paired)==18
    save('AxialPairs52',paired)
    beams, wall, axial, base = map(get, ['BeamLevels','WallLevels52','BaseAxial52','BaseOptions52'])
    assert all([int(r['storey']) for r in t] == list(range(1,26)) for t in (beams,wall,axial))
    assert sum(int(r['checks']) for r in beams)==12446
    assert sum(int(r['columns_over']) for r in axial)==121
    assert sum(int(r['zones75']) for r in get('Receivers'))==74
    assert [int(float(r['grid_mm'])) for r in wall] == [80,70,65,55,55,40,40]+[36]*18
    values = [r for r in base if r['size_mm']=='1700']
    assert len(values)==9 and max(float(r['axial_ref']) for r in values)<1
    assert max(float(r['upper_bound']) for r in values)<1
    assert len(get('Members'))==25659 and len(get('ClosedChecks'))==38
    assert read(DEST/'Summary.json')['energy_relative_error']<.0001
    columns = get('ColumnSummary52')
    inventory = get('Windows')
    reviews = []
    for c in columns:
        ref, = [r for r in inventory if r['job']==c['job']]
        trial = c['layout']+' '+c['variant']
        event = c['event']+' '+c['axis']
        levels = [w for w in get('WallActions') if w['trial']==trial and w['motion']==event]
        assert len(levels)==25 and abs(float(ref['sampled_PMM'])-float(c['sample_max']))<.000006
        peak = max(levels,key=lambda r:float(r['reference']))
        reviews.append(dict(trial=trial,motion=event,states=c['states'],samples=c['samples'],
                    screens=ref['screens'],over=ref['over'],refs=ref['references_above'],
                    gaps=ref['gaps'],plate=peak['reference'],grid=max(float(r['grid_ref']) for r in levels),
                    stress=max(float(r['grid_stress']) for r in levels),column=c['column']+' '+c['end'],
                    pmm=c['sample_max'],ends_over=c['ends_over'],samples_over=c['samples_over']))
    save('Reviewed52',reviews)
    assert [sum(int(r[k]) for r in reviews) for k in ['screens','over','states','refs','ends_over','samples_over']]==[180,0,23972,104,32,195]
    original = rows(REPORTS/'REVIEW_50/Building.csv')
    checks = rows(REPORTS/'T1_INTERACTION/ClosedChecks.csv')+get('ClosedChecks')
    compare=[]
    for a in original+get('Building'):
        variant = {'L5':'L5R40','T1':'Original','B21':'B21'}[a['model']]
        c, = [r for r in columns if r['variant']==variant and r['event']=='Gorkha']
        vals = {r['key']:r['ratio'] for r in checks if r['job']==c['job']}
        compare.append(dict(variant=variant,brace_mm=21 if variant=='B21' else 20,
                            states=a['states'],bisections=a['bisections'],relaxed=a['relaxed'],
                            drift_x=a['max_floor_edge_drift_X'],drift_y=a['max_floor_edge_drift_Y'],
                            base_x_kN=a['peak_base_shear_X_kN'],base_y_kN=a['peak_base_shear_Y_kN'],
                            yield_ref=vals['beam_yield'],compression_ref=vals['brace_design_compression'],
                            tension_ref=vals['brace_design_tension'],plate_ref=vals['plate_NMV'],pmm=c['sample_max'],
                            share=a['share']))
    save('Gorkha52',compare)
    data=[
      ('Typical beam','1–11, 14–24','650 × 1050','Keep typical section','S14 bending 0.94374. S24 0.89257.'),
      ('Transition beam','12','10 × 1100/1150, 10 × 650/1050','Also 8 × 900/1150, 2 × 800/1050','M2 beam 312 start · 0.92239.'),
      ('Outrigger beam','13','28 × 950/1150, 2 × 900/1150','Keep 28 receivers','M2 beam 1110 end · bending 0.98672.'),
      ('Cap beam','25','28 × 950/1150, 2 × 650/1050','Keep 28 receivers','M6 beam 517 end · links 0.99661.'),
      ('Column','1–25','1300 × 1300','Open · S1 option 1700 square','193 and 199 · 28Ø36 at saved forces only.'),
      ('Shear wall','1–25','600 gross incl. plate','Keep gross width for comparison','Shear share varies by cut and time.'),
      ('Plate','1–5 / 6–25','55 / 36','Option 80, 70, 65, 55, 55, 40, 40','S8–25 keep 36. Fixed forces only.'),
      ('Coupling beam','1–25','600 × 1500, clear 2000','Diagonal shear remains open','M2 event ref. 1.14945. Check rotation too.'),
      ('Brace','13 and/or 25','CHS 406.4 × 20 where fitted','Keep baseline. B21 separate.','B21 compression ref. 1.19693.'),
      ('FVD','13 and/or 25','Cd 5200, α 0.4, K 362478 kN/m','3000 kN and ±125 mm screens','M2/M4 20 each. M6 20 at each level.')]
    save('Sizing52',[dict(zip(['member','level','assignment','decision','evidence'],r)) for r in data])


if __name__=='__main__':
    build()
