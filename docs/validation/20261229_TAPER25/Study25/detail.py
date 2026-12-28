"""Read recorded actions only. Summarize like-for-like checks without changing the trial."""
from pathlib import Path
import csv, math
from collections import Counter
def read(f):
    with f.open(encoding='utf-8-sig',newline='') as s:return list(csv.DictReader(s))
def export(f,items):
    with f.open('w',encoding='utf8',newline='') as s:
        writer=csv.DictWriter(s,fieldnames=list(items[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(items)
def review(save):
    y=save.parent.parent/'Study23'
    old=y.parent/'Study22'
    ids={r['layout']:r['model_sha256'] for r in read(save/'Frame.csv')}
    assert len(ids)==7
    gov=[]
    for d in (y/'M0Ends',y/'M2/Ends',y/'M4/Ends',old/'M6/Ends'):
        signed=read(d/'Signed.csv')
        assert len(signed)==64
        for r in read(d/'Governing.csv'):
            case=r['layout']
            assert r['model_sha256']==ids[case]
            sub=[i for i in signed if i['beam']==r['beam'] and i['zone']==r['zone']]
            assert len(sub)==(16 if case in ('M4','M6') else 32)
            for s in sub:
                m,t,mr=[abs(float(s[k])) for k in ('My_kNm','T_kNm','Mr_kNm')]
                tor=t*(1+1050/650)/1.7
                for key,f in [('raw',1),('selector_1p005',1.005),('review_1p05',1.05)]:
                    assert math.isclose((m*f+tor)/mr,float(s[key]),rel_tol=1e-11)
                    assert float(r[key])>=float(s[key])
            m,t,mr=[abs(float(r[k])) for k in ('My_kNm','T_kNm','Mr_kNm')]
            tor=t*(1+1050/650)/1.7
            gov.append(dict(layout=case,method=r['method'],storey=6 if case in ('M4','M6') else 20,beam=r['beam'],zone=r['zone'],
                       node=r['node'],signed_cuts=len(sub),moment_kNm=m,tor_equiv_kNm=tor,Mr_kNm=mr,
                       raw=r['raw'],selector=r['selector_1p005'],review=r['review_1p05'],factor_at_unity=(mr-tor)/m,
                       action=r['action'],element=r['tag'],cut=r['cut'],source_sha256=r['source_sha256'],model_sha256=ids[case]))
    assert len(gov)==12 and sum(r['signed_cuts'] for r in gov)==256
    export(save/'WallEnds.csv',gov)
    methods=read(save/'Methods.csv')
    frame={r['layout']:r for r in read(save/'Frame.csv')}
    shares=read(save/'ESM_shares.csv')
    summary=[]
    for layout in sorted(ids):
        u=frame[layout]
        def peak(method):
            data=[r for r in methods if r['layout']==layout and r['method']==method and (r['basis']=='Strength screen')==(method in ('MRSM_ULS','Gravity'))]
            return max(data,key=lambda r:float(r['peak_use']))
        factors={}
        for axis in 'XY':
            cut=[r for r in shares if r['layout']==layout and r['axis']==axis and r['state']=='ULS']
            assert len(cut)==2
            for r in cut:
                assert abs(float(r['frame_pct'])+float(r['wall_pct'])-100)<1e-5
                assert math.isclose(float(r['wall_pct']),100*float(r['wall_kN'])/float(r['base_kN']),abs_tol=1e-5)
            for group in ['wall','frame']:
                factors[group+'_'+axis]=min(float(r[group+'_pct']) for r in cut)
        controls=sorted(r['method']+' / '+r['group'] for r in methods if r['layout']==layout and float(r['peak_use'])>1)
        summary.append(dict(layout=layout,gravity=peak('Gravity')['peak_use'],ESM_ULS_ref=peak('ESM_ULS')['peak_use'],ESM_SLS_ref=peak('ESM_SLS')['peak_use'],
                    MRSM_ULS_screen=peak('MRSM_ULS')['peak_use'],MRSM_SLS_ref=peak('MRSM_SLS')['peak_use'],frame25=u['frame25'],links=u['links'],
                    scwb=u['scwb'],**factors,above_reference=', '.join(controls) or 'None',link_zone=u['link_zone'],MRSM_check=peak('MRSM_ULS')['group'],
                    MRSM_location=peak('MRSM_ULS')['critical'],model_sha256=ids[layout]))
    export(save/'LayoutReview.csv',summary)
    print('Twelve wall ends, 256 signed cuts.',Counter(r['above_reference'] for r in summary))
