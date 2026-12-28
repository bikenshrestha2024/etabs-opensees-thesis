"""U800 source-panel recheck and per-layout CHS and net wall sizing diagnostics.
The saved frame and plate registers govern common details. Bars selected here are
individual demand screens, not permission to use a different cage by layout.
"""
from pathlib import Path
import csv,sys,math,hashlib,json
sys.path.insert(0,str(Path.cwd()))
from components.nbc105 import reinforcement_design as rd
from components.ui.opensees_studio_case import load_case

def export(path,data):
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,list(dict.fromkeys(k for r in data for k in r)),lineterminator='\n')
        w.writeheader()
        w.writerows(data)

def run(study,root,panels_only=False):
    def read(p):
        with p.open(encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))
    rows=read(root/'Weights.csv')
    hashes='|'.join(r['model_sha256'] for r in rows)
    assert hashlib.sha256(hashes.encode()).hexdigest()=='84f72e6abbbbaa99157746c840d49c36481c196584e076592346e481e204fb9f'
    rd.FY=550.0  # local analysis process only. CHS grade stays 345 MPa.
    assert rd.BRACE_FY==345.
    slabs,braces,piers=[],[],[]
    for i,r in zip((0,1,3,5),rows,strict=True):
        m=r['layout']
        case=load_case(study/m)
        sha=case.model_sha256
        assert m==f'M{i}' and sha==r['model_sha256']
        info=dict(layout=m,model_sha256=sha,rebar_MPa=rd.FY)
        b=rd.design_slabs(case)
        assert len({p['slab'] for p in b})==len(b)==350
        for p in b:
            assert p['thickness_mm']==140 and p['fck_MPa']==45 and math.isclose(p['load_kN_m2'],1.2*p['dead_kN_m2']+1.5*p['live_kN_m2'])
            assert math.isclose(p['live_kN_m2'],1.5 if math.isclose(p['z_m'],100.) else 4.)
            strips=p.pop('strips')
            assert len(strips)==4
            marks={k.replace(' ','_')+'_mm':f"{v['bar_mm']:g} @ {v['spacing_mm']:g}" for k,v in strips.items()}
            slabs.append(dict(**info,**p,**marks))
        if panels_only:continue
        folders=rd.design_folders(case.root,sha)
        assert len(folders)==49
        a,place,_=rd.gather(case.payload,sha,folders,frame_alone=case.root)
        a.adjacent={k:rd.BRACE_NEIGHBOUR for k in a.adjacent}
        bars=rd.design_braces(case.payload,a,place)
        assert len(bars)==(0,20,0,56,36,112,72)[i]
        for row in bars:
            # End hardware is provisional. Compare support workpoints and the native length.
            fy=rd.BRACE_FY
            area=math.pi*20*(406.4-20)
            radius=math.sqrt(406.4**2+366.4**2)/4.
            _,pin=rd.brace_strengths(area,1000*row['length_m']/radius,fy,row['buckling_alpha'])
            braces.append(dict(**info,**row,workpoint_buckling_kN=pin,
                workpoint_use=max(row['tension_kN']/row['yield_kN'],row['compression_kN']/pin)))
        walls=rd.design_walls(a,practical=True)
        assert len(walls)==225
        for row in walls:
            piers.append(dict(**info,**{key:json.dumps(v,sort_keys=True) if isinstance(v,(dict,list)) else v for key,v in rd._clean(row).items()}))
        print(m,len(bars),max(y['use'] for y in walls),flush=True)
    export(root/'Panels.csv',slabs)
    print('Panels',len(slabs),max(p['use'] for p in slabs),sum(bool(p['reason']) for p in slabs))
    if not panels_only:
        export(root/'Braces.csv',braces)
        export(root/'PierSizing.csv',piers)
        for kind,items in [('Braces',braces),('PierSizing',piers)]:
            print(kind,len(items),max(p['use'] for p in items),sum(bool(p['reason']) for p in items))

if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]),Path(sys.argv[2]),'--panels-only' in sys.argv)
