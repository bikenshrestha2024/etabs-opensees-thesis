"""Trace the eight archived upper reaction flags to the same ends by nodes and geometry.

The archived records are used only here, downstream of design.
"""
import json,hashlib
from audit import HERE,read,write,close

OLD=HERE.parents[1]/'WidthReview/Options/Mesh105_yield_offset'
PINS={'Sources.csv':'113d9ae48bfdd3cbe36b1d976fac5c8af9f9743e78045c2f53dda185eed2d3be',
      'Beams.csv':'e78c5ed318c405dc9e44abd0feec7efddc4e973cd2181269733c2a2f693a88e8',
      'Demand.json':'17c6cc3f7d41bb7a7a45ccbdd98ce023beed711ef554ac424ee4d456ada9ccc0'}

def demands(folder):
    return {r['beam']:r for r in json.loads((folder/'Demand.json').read_bytes())}

def record(x):
    d=min(float(x[k+'_d_mm'])for k in ('top','bottom'))
    v=max(float(x[k+'_kN'])for k in ('capacity','analysis','max_pull'))
    ve=1.05*v+2*float(x['T_kNm'])
    tau=ve/.8/d
    close(tau,x['max_pull_tau_MPa'])
    return d,ve,tau

def trace(dest):
    assert __debug__
    for name,digest in PINS.items():
        assert hashlib.sha256((OLD/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==digest
    old=demands(OLD)
    flagged={(r['beam'],r['zone']):r for r in read(OLD,'Beams')if r['max_pull_reason']or float(r['max_pull_use'])>1}
    assert len(flagged)==8 and {int(k[0])for k in flagged}=={379,387,395,403,528,529,530,531}
    for branch in ('DirectPull','AnnexB','YieldCap'):
        parent=dest/branch
        new=demands(parent)
        beams={(r['beam'],r['zone']):r for r in read(parent,'Beams')}
        for (beam,end),r in flagged.items():
            q,w=old[beam],new[beam]
            for k in ('nodes','xy','axis','apex'):
                assert q[k]==w[k]
            for k in ('left','right','clear'):
                close(q[k],w[k])
            now=beams[beam,end]
            assert now['storey']==r['storey']
            close(int(now['storey'])*4,w['z'])
            close(int(r['storey'])*3.8,q['z'])
            od,ov,ot=record(r)
            nd,nv,nt=record(now)
            held=ov/(.8*nd)
            close(nt-ot,held-ot+nt-held)
            yield dict(current_branch=branch,beam=beam,zone=end,floor=now['storey'],apex=w['apex'],
                       previous_d_mm=od,current_d_mm=nd,previous_Veq_kN=ov,current_Veq_kN=nv,
                       previous_apex_kN=q['force'],current_apex_kN=w['force'],
                       previous_local_MPa=r['tau_MPa'],current_local_MPa=now['tau_MPa'],
                       previous_upper_MPa=ot,current_upper_MPa=nt,
                       depth_and_bars_change_MPa=held-ot,actions_change_MPa=nt-held,
                       current_local_margin_mm=nd*(1-float(now['tau_MPa'])/4.),
                       current_upper_margin_mm=nd-nv/3.2,current_upper_flag=nt>4.,
                       current_shift_mm=now['inward_mm'],current_max_reaction_kN=now['max_pull_kN'],
                       current_local_reaction_kN=now['pull_kN'])

if __name__=='__main__':
    dest=HERE/'Common'
    rows=list(trace(dest))
    assert len(rows)==24
    write(dest/'EightZones.csv',rows)
    for i in range(0,24,8):
        group=rows[i:i+8]
        print(group[0]['current_branch'],sum(r['current_upper_flag']for r in group),max(r['current_local_MPa']for r in group),
              max(r['current_upper_MPa']for r in group),min(r['current_upper_margin_mm']for r in group))
