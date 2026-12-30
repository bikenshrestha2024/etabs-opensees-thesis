"""Review 47, frozen M5 elastic assignments. Reads published inputs, never invokes a solver."""
from pathlib import Path
import csv,gzip,math,sys
from collections import Counter
here=Path(__file__).resolve().parent
base=Path.cwd()/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050'
prev=base/'REVIEW_46'
peer=base/'OUTRIGGER_BEAMS_30'
def read(f):
    with (gzip.open(f,'rt',encoding='utf-8-sig') if f.suffix=='.gz' else f.open(encoding='utf-8-sig',newline=''))as stream:
        return list(csv.DictReader(stream,strict=True))
def peak(rr,k):return max(float(r[k]) for r in rr)
def close(a,b):
    assert math.isclose(float(a),float(b),rel_tol=1e-8,abs_tol=1e-8),(a,b)
def single(rr,**fields):
    r,=[r for r in rr if all(r[k]==v for k,v in fields.items())]
    return r
def create():
    bar_data=read(here/'BarsFull/WallBars.csv')
    frames=here/'Response'
    phases=read(frames/'Response.csv')
    cases=read(peer/'Result.csv')
    receivers=[r for r in read(prev/'MemberPair.csv')if r['receiver']=='1']
    assert len(receivers)==len(set(r['beam']for r in receivers))==56
    hs=read(here/'Header/Verified/HeaderSummary.csv')
    walls=read(here/'Wall/Compare.csv')
    conditional=read(here/'Column/ColumnSensitivity.csv')
    per_beam=[]; per_level=[]; summary=[]; trials=read(prev/'SizingTrials.csv'); cuts=[]
    flags={'287','295','321','331'}
    for m,brace,D,T in [('A','406.4 × 20',406.4,20),('B','508 × 18',508,18)]:
        def frame(n):return read(frames/('Frame_'+m)/(n+'.csv.gz'))
        a=single(phases,variant=m)
        peer_row=single(cases,building='Codex assembly '+m)
        h=single(hs,variant=m)
        b=frame('Beams');legs=frame('Braces');cols=frame('Columns');j=frame('Joints');cb=frame('Headers')
        assert a['model_sha256']==h['model_sha256']==single(read(frames/('Frame_'+m)/'Summary.csv'),variant=m)['model']
        assert len(b)==5334 and len(legs)==112 and len(cols)==450 and len(j)==900 and len(cb)==600
        assert len({r['beam']for r in b})==750
        for r in b:
            close(r['governing'],max(float(r['tau_MPa'])/4,*[float(r[k])for k in ('links','outer','moment_use','mechanism','pitch_use')]))
        for s,z in [('13',48.),('25',95.8)]:
            receivers_at_level=[r for r in receivers if r['storey']==s]
            for r in receivers_at_level:
                rb=[t for t in b if t['beam']==r['beam']]
                assert len({(v['method'],v['zone']) for v in rb})==len(rb)==9
                for t in rb:
                    assert float(t['unbalance_kN'])>0
                    close(t['width_mm'],r['trial_mm']);close(t['depth_mm'],r['depth_mm']);close(t['z_m'],z+3.8)
                g=max(rb,key=lambda v:float(v['governing']))
                per_beam.append(dict(model=m,storey=s,beam=r['beam'],width_mm=r['trial_mm'],depth_mm=r['depth_mm'],
                        parent=r['Base'],saved=r[m],matched=g['governing'],method=g['method'],zone=g['zone'],
                        shear_torsion=peak(rb,'tau_MPa')/4,mechanism=peak(rb,'mechanism'),apex_kN=peak(rb,'unbalance_kN'),
                        original_flag='YES' if r['beam'] in flags else 'NO'))
            rb=[r for r in per_beam if r['model']==m and r['storey']==s]
            rl=[r for r in legs if float(r['z_m'])==z]
            assert len(rb)==28 and len(rl)==56
            per_level.append(dict(model=m,storey=s,brace_mm=brace,beams=len(rb),brace_count=len(rl),
                    apex_kN=peak(rb,'apex_kN'),receiver=peak(rb,'matched'),shear_torsion=peak(rb,'shear_torsion'),
                    mechanism=peak(rb,'mechanism'),brace=peak(rl,'use'),governing_beam=max(rb,key=lambda r:float(r['matched']))['beam']))
        wc=read(here/'Wall'/m/'WallLines.csv')
        assert len({(r['storey'],r['cut'],r['line']) for r in wc})==len(wc)==450
        for r in wc:
            close(float(r['net_RC_m2'])+float(r['steel_m2']),r['gross_m2'])
            close(r['plate_mm'],55 if int(r['storey'])<=5 else 36)
            area=float(r['steel_m2'])
            cap=.9*.6*345*area*1000
            cuts.append(dict(model=m,storey=r['storey'],line=r['line'],cut=r['cut'],plate_mm=r['plate_mm'],steel_m2=area,
                      net_RC_m2=r['net_RC_m2'],case=r['V_in_kN_case'],whole_line_kN=r['V_in_kN'],plate_reference_kN=cap,
                      reference_only=abs(float(r['V_in_kN']))/cap))
        w13=single(walls,variant=m,group='S13',action='V_in_kN')
        sc=[v for v in j if v['roof']=='False']
        assert len(sc)==864 and all((r['SCWB']=='pass')==(float(r['ratio'])>float(r['required']))for r in sc)
        ref=[v for v in conditional if v['model']==m]
        assert len(ref)==72 and len(set(v['column']for v in ref))==72
        for v in ref:close(v['ordinary_PM'],single(cols,column=v['column'])['PM'])
        for f,v in [('weight_kN',a['applied_kN']),('T1_s',a['T1_s']),('braces',peak(legs,'use')),('coupling',peak(cb,'ratio'))]:
            close(peer_row[f],v)
        for k in 'XY':close(peer_row['shear_'+k+'_kN'],a['MRSM_E0_V_kN_'+k])
        dlimit=.053*200000/(1.25*345)
        rr=[v for v in per_beam if v['model']==m]
        pflag=[v for v in rr if v['original_flag']=='YES']
        assert len(pflag)==4 and {v['beam']for v in rr if float(v['parent'])>1}==flags
        stats=dict(model=m,brace_mm=brace,weight_added_kN=peer_row['weight_change_kN'],DT=D/T,DT_limit=dlimit,DT_use=D/T/dlimit,
           adjacent_ratio=peer_row['adjacent'],three_ratio=peer_row['three'],beam=peak(b,'governing'),receiver=peak(rr,'matched'),
           four=peak(pflag,'matched'),brace=peak(legs,'use'),column=max(peak(cols,'strength_use'),peak(cols,'supplemental')),
           pm=peak(cols,'PM'),scwb_min=min(float(v['ratio']) for v in sc),joint_links=peak(j,'link_use'),coupling=peak(cb,'ratio'),
           mrsm_shear=h['highest_ratio'],wall_peak_kN=peak(wc,'V_in_kN'),S13_kN=w13['magnitude'],S13_change_pct=w13['change_pct'],
           plate_reference=peak([v for v in cuts if v['model']==m],'reference_only'),
           conditional_over=sum(v['status']=='OVER' for v in ref),outside=sum(v['status']=='OUTSIDE_CURVE'for v in ref),
           max_finite=peak([v for v in ref if v['conditional_PM']],'conditional_PM'))
        summary.append(stats)
        def add(family,test,value,basis,before='',status=None):
            trials.append(dict(model='Matched '+m,case='M5',member=family,check=test,assigned='L5R40',trial='Wider + '+brace,
                         baseline=before,proposed=value,status=status or ('WITHIN' if float(value)<=1 else 'OVER'),basis=basis))
        for l in per_level[-2:]:
            add('Beam','S'+l['storey']+' receiver',l['receiver'],'28 widened receivers. Matched elastic forces, no residual credit. Beam '+l['governing_beam'],
                peak([v for v in rr if v['storey']==l['storey']],'parent'))
            add('Brace','S'+l['storey']+' force',l['brace'],'56 legs. Elastic demand with pinned buckling and tension resistance. Cyclic response pending.')
        for v in pflag:add('Beam','S13 beam '+v['beam'],v['matched'],'Original flag retained. Matched '+v['method']+' '+v['zone'],v['parent'])
        add('Brace','D/t comparison',stats['DT_use'],'Conditional highly ductile tube comparison. Design thickness equals model thickness.')
        add('Column','Ordinary combinations',stats['column'],'450 fixed cages with original bars. Amplification checked separately.')
        add('Column','2.75 sensitivity',stats['max_finite'],'Conditional. 12 finite over, 20 outside axial domain without a numeric ratio, 40 within.')
        add('Joint','Strong column',1.2/stats['scwb_min'],'Minimum required divided by provided ratio. 864 nonroof checks and 36 roof waivers.')
        add('Joint','Shear links',stats['joint_links'],'900 joint directions. Link demand only after concrete credit.')
        add('Coupling beam','Combined actions',stats['coupling'],'Held diagonals. Four automatic bar-choice gaps in separate sizing routine.')
        add('Coupling beam','MRSM shear',stats['mrsm_shear'],'100 openings, six 96-mode cases. Separate shear comparison.')
        add('Shear wall','S13 shear change','',f"Elastic shear increases {float(w13['change_pct']):.2f}% at P2.1. No concurrent split.",status='REFERENCE')
        add('Steel plate','Whole line / steel',stats['plate_reference'],'All face cuts. Entire elastic line shear divided by plate-only capacity. No load fraction assigned.',status='REFERENCE')
        add('Shear wall','Simultaneous actions','','Matched nonlinear response still required. No member approval.',status='PENDING')
        for tag,title in [('assigned','Assigned bars'),('common','Common alternative')]:
            field=m+'_'+tag+'_'
            over=sum(bool(r[field+'reason'])for r in bar_data)
            add('Shear wall',title,peak(bar_data,field+'governing'),
                f'{over} flags on 225 piers. '+('Unchanged A/B reinforcement.' if tag=='assigned' else '195 changed piers under fixed elastic forces. Uninstalled.'),status='OVER' if over else 'REFERENCE')
        add('Shear wall','Load-only links',peak(bar_data,m+'_load_horizontal'),'Horizontal reinforcement demand at shear factor 1.0. Separate from required capacity steel.',status='REFERENCE')
    return dict(Matched=summary,Levels=per_level,Receivers=per_beam,PlateReference=cuts,SizingTrials=trials,Response47=phases,ColumnSensitivity=conditional,
               Coupling=hs,WallResponse=walls)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    reports=create()
    output=Path(sys.argv[1]);output.mkdir()
    for name,values in reports.items():
        with (output/(name+'.csv')).open('x',encoding='utf8',newline='')as stream:
            w=csv.DictWriter(stream,fieldnames=list(values[0]),lineterminator='\n')
            w.writeheader();w.writerows(values)
        print(name,len(values))
