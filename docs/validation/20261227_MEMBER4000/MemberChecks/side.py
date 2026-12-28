"""Separate project IS stress sensitivities, distinct from primary checks.
Run after 'check.py common'. Reuses only this study's validated saved actions."""
from collections import Counter
import json,math
import numpy as np
import check as c

def main():
    assert __debug__
    hashes,summaries,_,parts=c.joined(c.BATCH)
    schedule=json.loads((c.HERE/'Common.json').read_bytes())
    assert schedule['model_hashes']==hashes and not schedule['approved']
    rows=[]
    for name,a in zip(c.BATCH,parts,strict=True):
        w={r['pier']:r for r in c.read(c.HERE/name/'Piers.csv')}
        cb={r['beam']:r for r in c.read(c.HERE/name/'Coupling.csv')if r['variant']==schedule['diagonals']}
        assert len(w)==225 and len(cb)==100
        # Both cuts for every segment are preserved. Recover the direct shear
        # maximum and controlling case independently of the diagonal area check.
        envelope=np.abs(a.wall_g[...,1])+np.abs(a.wall_e[...,1])
        direct={}
        for j,member in enumerate(a.walls):
            idx,face=np.unravel_index(envelope[:,j].argmax(),envelope[:,j].shape)
            shear=envelope[idx,j,face]
            key=member['member']
            if key in direct and direct[key][0]>=shear: continue
            labels=('BOTTOM','TOP')if key in w else ('LEFT','RIGHT')
            direct[key]=(shear,a.names[idx],labels[face],member['z_low_m'],member['z_high_m'])
        assert len(direct)==325 and set(direct)==set(w)|set(cb)
        for key,(v,case,face,lo,hi)in direct.items():
            data=w[key]if key in w else cb[key]
            assert math.isclose(v,float(data['V_kN']))
            if key in w:
                dim=float(data['length_mm'])
                widths={'RC pier gross':600.,'RC pier net':564.}
                axial=float(data['N_min_kN'])
                length=float(data['wall_length_mm'])
            else:
                dim=1000.*float(data['depth_m'])
                widths={'Coupling gross depth':600.}
                axial=length=None
            for label,t in widths.items():
                calc=c.rd.core_limits(fck=45,width=t,depth=dim,force=v,axial_min=axial,wall_length=length)
                if label=='RC pier gross':assert math.isclose(calc['is_shear_use'],float(data['is_shear_use']))
                row={k:value for k,value in calc.items()if k in ('is_shear_MPa','is_limit_MPa','is_shear_use','is_basis')}
                rows.append(dict(layout=name,model_sha256=hashes[name],basis=label,member=key,case=case,face=face,
                                 z_low_m=lo,z_high_m=hi,RC_width_mm=t,d_mm=.8*dim if key in w else dim,
                                 V_kN=v,**row,above_one=bool(row['is_shear_use']>1.)))
        assert sum(r['above_one']for r in rows if r['layout']==name and r['basis']=='RC pier gross')==int(summaries[name]['IS_side_flags'])
    assert len(rows)==3850
    out=[]
    for label in ['RC pier gross','RC pier net','Coupling gross depth']:
        for name in [*c.BATCH,'All']:
            group=[r for r in rows if r['basis']==label and (r['layout']==name or name=='All')]
            worst=max(group,key=lambda x:x['is_shear_use'])
            out.append(dict(group=name,basis=label,checked=len(group),over_one=sum(r['above_one'] for r in group),
                   governing_layout=worst['layout'],member=worst['member'],case=worst['case'],use=worst['is_shear_use']))
            if name=='All':print(out[-1])
    c.write(c.HERE/'SideChecks.csv',out)
    c.write(c.HERE/'SideOver.csv',[r for r in rows if r['above_one']])

if __name__=='__main__': main()
