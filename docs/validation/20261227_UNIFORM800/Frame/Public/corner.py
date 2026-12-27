"""Core corner support-plane bound for the 16 revised U800 spans. Forces held or increased."""
import sys,json
from pathlib import Path
from frame import save,sha
from verify_balance import read

def check(study,out):
    model=study/'M0/OpenSees_Complete_Model_Data_V118.json'
    assert sha(model)==next(r['model_sha256']for r in read(out/'Sources.csv')if r['layout']=='M0')
    p=json.loads(model.read_bytes())
    b=json.loads((out/'Raw/Balanced.json').read_bytes())[0]
    data={(r['beam'],r['zone']):r for r in b}
    walls={}
    for wall in p['shells']:
        if wall['category']!='SHEAR WALL':continue
        assert wall['properties']['thickness']==.6
        x,y=[p['nodes'][str(u)]for u in wall['nodes'][:2]]
        axis=0 if abs(x[0]-y[0])>1.e-7 else 1
        for n in wall['nodes']:walls.setdefault(n,set()).add(axis)
    checks=[]
    for r in b:
        if 'top_outer'not in r:continue
        start,end=[data[r['beam'],k]for k in ('START','END')]
        nodes=(p['frames'][start['segments'][0]]['nodes'][0],p['frames'][end['segments'][-1]]['nodes'][1])
        corner=next(n for n in nodes if n in walls)
        assert walls[corner]=={0,1} and r['span_m']==6.
        strength=max(start['Mr_hogging_kNm']+end['Mr_sagging_kNm'],end['Mr_hogging_kNm']+start['Mr_sagging_kNm'])
        cap=r['V_capacity_kN']
        alternate=cap+1.4*strength*(1/5.05-1/5.35)
        d=min(r['bottom_effective_mm'],r['top_effective_mm'])
        V=max(alternate,r['V_analysis_kN'],r.get('V_brace_pull_kN',0))
        stress=(1.05*V+2*r['T_kNm'])*1000/(800*d)
        checks.append(dict(beam=r['beam'],zone=r['zone'],floor=round(r['z_m']/3.8),corner_node=corner,wall_axes='XY',Vcapacity_535_kN=cap,
              Vcapacity_505_kN=alternate,Vheld_kN=V,T_kNm=r['T_kNm'],d_mm=d,tau_535_MPa=r['hoops']['stress_MPa'],tau_505_MPa=stress,
              over_4_MPa=stress>4.,status='HOLD'))
    assert len(checks)==48
    save(out/'CornerFace.csv',checks)
    print(sum(r['over_4_MPa']for r in checks),len({r['beam']for r in checks if r['over_4_MPa']}),max(checks,key=lambda r:r['tau_505_MPa']))
if __name__=='__main__':
    assert __debug__
    check(*map(Path,sys.argv[1:]))
