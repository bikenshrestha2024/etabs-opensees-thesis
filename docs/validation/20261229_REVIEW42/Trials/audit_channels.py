"""Read-only Depth650 recorder audit. python -B audit_channels.py CASE_XY_DIR NEW_DEST
CASE_XY_DIR may be a completed run root or its NONLINEAR_RC/XY or YX directory.
Coverage describes saved numerical records only. Neither equilibrium nor strength is certified.
"""
import csv, hashlib, json, os, re, sys
from collections import defaultdict, Counter
from pathlib import Path
import psutil
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[k]='1'
os.environ['MKL_THREADING_LAYER']='SEQUENTIAL'
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:os.nice(15)
import numpy as np
if not __debug__:raise RuntimeError("Assertions must be enabled")
def sha(path):
    with path.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def read(path):return json.loads(path.read_bytes())
def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as fp:yield from csv.DictReader(fp)
def write(path,data):
    with path.open('x',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        w.writeheader();w.writerows(data)
def eq(x,y,rtol=1e-7,atol=1e-8):
    np.testing.assert_allclose(x,y,rtol=rtol,atol=atol,equal_nan=False)
def finite(x):
    assert np.isfinite(x).all(),'Nonfinite response'
    return x
def matrix(path):
    with path.open(encoding='utf-8-sig')as fp:
        names=next(csv.reader(fp))
        x=finite(np.loadtxt(fp,delimiter=',',ndmin=2))
    assert len(names)==x.shape[1]==len(set(names)) and names[0]=='time_s',path.name
    return names,x
def usage():
    if psutil.virtual_memory().available<1.75*2**30:raise RuntimeError('Low available memory, defer audit')
def case_folder(src):
    if (src/'Completed.json').is_file():
        return src/'NONLINEAR_RC'/read(src/'Completed.json')['orientation']
    return src

class Audit:
    def __init__(self,folder):
        self.h=folder
        self.root=folder.parent.parent
        self.stats=dict(run=self.root.name,status='INCOMPLETE',scope='Recorder review only',design_release='NO')
        self.cover=[];self.peaks={};self.splits=[]
        self.device_rows=[];self.braces_out=[]
    def log(self,source,note='',status='CHECKED',n='',width='',size=''):
        self.cover.append(dict(source=source,status=status,rows=n,columns=width,bytes=size,note=note))
    def record(self,mode,kind,ch,low,high,tag,member,value,tm=''):
        k=mode,kind,ch
        prev=self.peaks.get(k)
        if prev:
            low=min(low,prev['min']);high=max(high,prev['max'])
            if abs(value)<=abs(prev['signed_at_abs_peak']):
                prev.update(min=low,max=high)
                return
        self.peaks[k]=dict(scope=mode,category=kind,channel=ch,min=low,max=high,
                          signed_at_abs_peak=value,tag=tag,member=member,elapsed_s=tm,
                          record_s='' if tm=='' else self.start+tm)
    def series(self,kind,ch,x,names,tags=None,mode='Accepted',times=None):
        x=np.asarray(x).reshape(-1,len(names))
        i,j=np.unravel_index(np.abs(x).argmax(),x.shape)
        self.record(mode,kind,ch,x.min(),x.max(),'' if tags is None else tags[j],names[j],
                    x[i,j],(self.time if times is None else times)[i])
    def gate(self):
        usage()
        d,h=self.root,self.h
        done=read(d/'Completed.json')
        summary=read(h/'Case_Summary.json')
        g=read(h/'Accepted_History_Completion_Gate.json')
        cfg=read(d/'Nonlinear_RC_Config.json')
        u=read(d/'Inputs.json');plan=u['plan']
        self.i=u
        assert done['status']=='NONLINEAR_RC_PROCESS_FINISHED'
        assert summary in done['summary']['cases'] and summary['completion_gate']==g
        assert summary['status'].startswith('COMPLETED') and g['time_monotonic'] and g['accepted_channels_finite']
        assert done['orientation']==plan['orientation']==summary['orientation']==h.name
        assert done['event']==plan['event']==summary['pair_id']
        assert done['model_sha256']==u['model_sha256']==summary['model_sha256']==cfg['expected_model_sha256']
        iso=h.parent/'isolated_model'
        assert sha(iso/'OpenSees_Complete_Model_Data_V118.json')==u['model_sha256']
        config=iso/'OpenSees_Complete_Model_Config_V118.json'
        assert sha(config)==u['config_sha256']
        core=read(config)['core_trial']
        schedule=core.get('plate_schedule_mm') or [core['wall_plate_mm']]*25
        assert len(schedule)==25 and all(0<t<600 for t in schedule)
        self.start=plan['start_s']
        self.stats.update(layout=u['layout'],event=plan['event'],orientation=h.name,start_s=self.start,
            end_s=self.start+g['achieved_time_s'],input_duration_s=g['full_record_duration_s'],
            gate=g['status'],full_record=g['full_record_completed'],model_sha256=u['model_sha256'],
            config_sha256=u['config_sha256'],plate_mm=' '.join(f'{n:g}'for n in schedule),
            energy_balance=summary['energy_balance_status'],source_bytes=sum(p.stat().st_size for p in h.iterdir()if p.is_file()))
        diag=summary['diagnostics']
        assert plan['tolerance']==cfg['convergence_tolerance']==diag['accepted_test_tolerance']==diag['convergence_tolerance']
        assert cfg['final_relaxed_tolerance'] is None and diag['final_relaxed_tolerance'] is None
        self.r=read(h/'Full_Recorder_Index.json')
        self.a=read(h/'Member_History_Index.json')
        assert self.r['status']=='COMPLETE'
        for field in ('unread_elements','unavailable_responses'):
            out=self.r[field];self.stats[field]=len(out)
            self.log(field,str(out)[:450] if out else '', 'UNAVAILABLE' if out else 'CHECKED',len(out))
        name='BaseShear_RoofDisplacement_'+h.name+'.csv'
        labels,v=matrix(h/name)
        t=self.time=v[:,0];self.n=len(t)
        dt=np.diff(t)
        assert self.n==g['accepted_states']==self.r['samples']==diag['accepted_steps']+1
        assert t[0]==0 and (dt>0).all() and dt.max()<=plan['dt_s']+1e-8
        for end in (g['requested_duration_s'],g['achieved_time_s'],self.r['through_s'],plan['duration_s'],summary['physical_time_s']):eq(t[-1],end)
        eq([dt.min(),dt.max()],[g['min_accepted_step_s'],g['max_accepted_step_s']])
        perf,y=matrix(h/'Step_Performance.csv')
        eq(y[:,0],t[1:],rtol=5.1e-6)
        eq(y[:,perf.index('dt_s')],dt,rtol=5.1e-6)
        for j in range(1,len(labels)):
            self.series('Building',labels[j],v[:,j],['global'])
        for axis in 'XY':
            col='base_shear_'+axis+'_kN'
            eq(abs(v[:,labels.index(col)]).max(),summary['peak_'+col])
        self.stats.update(accepted_states=self.n,accepted_steps=self.n-1,min_dt_s=dt.min(),max_dt_s=dt.max(),
            reduced_steps=int((dt<plan['dt_s']-1e-9).sum()),tolerance=plan['tolerance'])
        self.log(name,'Initial state plus accepted steps',n=len(t),width=len(labels),size=(h/name).stat().st_size)
        self.log('Step_Performance.csv','Printed clock precision, including bisected steps',n=len(y),width=len(perf),size=(h/'Step_Performance.csv').stat().st_size)
        self.summary=summary
    def catalog(self):
        a,r=self.a,self.r
        layout=self.i['layout']
        assert layout in {f'M{i}'for i in range(7)}
        num=int(layout[1])
        self.nb=(0,20,0,56,36,112,72)[num]
        self.nf=(0,0,20,0,20,0,40)[num]
        target={'BEAM':3300,'COLUMN':450,'WALL':3200,'COUPLING BEAM':100,'STEEL BRACE':self.nb,'DAMPER':self.nf}
        inv=read(self.h/'Nonlinear_Member_Inventory.json')
        assert not inv['problems'] and {u['category']:u['nonlinear']for u in inv['members']}==target
        assert {u['category']:u['elements']for u in inv['members']}==target
        del target['DAMPER']; del target['STEEL BRACE']
        if self.nb:target['BRACE']=self.nb
        target['PIER']=375
        self.group={g['category']:g for g in a['groups']}
        assert len(a['groups'])==len(target) and set(self.group)==set(target)
        first=0; tags=set()
        for g in a['groups']:
            kind=g['category'];n=target[kind];ch=g['channels']
            assert len(g['members'])==n and g['first']==first and len(set(ch))==len(ch)
            if kind!='PIER':
                ix=set(g['tags']);assert len(ix)==len(g['tags'])==n and tags.isdisjoint(ix)
                tags|=ix
            assert len(set(g['members']))==(750 if kind=='BEAM' else n)
            first+=n*len(ch)
            self.stats[kind.lower().replace(' ','_')]=n
        assert 1+first==a['columns']
        self.stats.update(fvd=self.nf,brace=self.nb)
        assert read(self.root/'Completed.json')['devices']==self.nf
        self.br=read(self.h/'Buckling_Braces.json')['braces']
        self.brace_by={str(b['source']):b for b in self.br}
        assert len(self.br)==len(self.brace_by)==self.nb
        if self.nb:
            z=self.group['BRACE']
            assert {int(b['tag']):str(b['source'])for b in self.br}==dict(zip(z['tags'],z['members']))
        wall=self.group['WALL']
        assert dict(zip(wall['members'],wall['tags']))==r['wall_shell_tags']
        shell=r['shell_elements']
        assert set(wall['tags'])==set(shell['wall'])
        assert set(shell['steel_plate'])=={8000000+int(i)for i in wall['members']}
        assert len(shell['steel_plate'])==3200 and len(set(shell['slab']))==7000
        self.stats.update(plate=3200,slab=7000)
        cb=self.group['COUPLING BEAM']
        assert dict(zip(cb['members'],cb['tags']))==r['coupling_hinges']
        self.log('Inventory','Unique solver tags and sources, including physical cuts and brace hosts',n=len(tags))
    def members(self):
        usage()
        t,a=self.time,self.a
        sel=[];due=-np.inf
        assert a['step_s']>0 and a['first_column']=='time_s' and a['data']=='Member_History.f32'
        for j,sec in enumerate(t):
            if sec>=due-1e-9:sel.append(j);due=sec+a['step_s']
        self.sel=sel
        path=self.h/a['data']
        size=path.stat().st_size
        assert size==4*a['columns']*len(sel),'Binary size disagrees with adaptive accepted clock'
        x=np.memmap(path,dtype='<f4',mode='r',shape=(len(sel),a['columns']))
        times=t[sel]
        eq(x[:,0],times,rtol=8e-8)
        self.joint={}
        for kind,g in self.group.items():
            names,ch=g['members'],g['channels']
            n=len(names);w=len(ch);offset=1+g['first']
            z=x[:,offset:offset+n*w].reshape(len(sel),n,w)
            # Bound peak extraction memory and retain original member ids.
            for i in range(0,len(sel),20):
                y=finite(np.ascontiguousarray(z[i:i+20]))
                for j,field in enumerate(ch):
                    self.series(kind,field,y[:,:,j],names,g.get('tags'),'Sampled f32',times[i:i+len(y)])
            for field in {'BRACE':['N'],'COUPLING BEAM':['V_kN','slip_m'],'COLUMN':['N'],'PIER':['V_kN','V_PLATE_kN']}.get(kind,[]):
                if field in ch:self.joint[kind,field]=z[:,:,ch.index(field)].copy()
            if kind=='PIER':
                plate=sum('PLATE' in field for field in ch)
                self.stats['sampled_plate_channels']=plate
                if plate!=6:self.log('Plate interactions',f'{plate}/6 components recorded','PARTIAL')
        self.stats.update(member_snapshots=len(sel),member_last_s=float(times[-1]),member_step_s=a['step_s'],member_bytes=size)
        self.log(path.name,'Every due accepted state, sampled channels only',n=len(sel),width=a['columns'],size=size)
    def native(self):
        h,r=self.h,self.r
        targets=read(h/'Wall_Coupling_Targets.json')
        assert {str(i):tag for i,tag,ns in targets['walls']}==r['wall_shell_tags']
        assert len(targets['walls'])==3200
        hinges=targets['hinges']
        assert len(hinges)==100 and set(hinges)==set(r['coupling_hinges'])
        hinge_tags=[r['coupling_hinges'][i]for i in hinges]
        def comp(n):return [f'node{i+1}_{q}'for i in range(n)for q in ['FX','FY','FZ','MX','MY','MZ']]
        extra=[dict(file='Wall_Peak_Global_Force.out',tags=[tag for i,tag,ns in targets['walls']],
               source=[str(i)for i,tag,ns in targets['walls']],channels=comp(4)),
               dict(file='Coupling_Beam_Peak_Force.out',tags=hinge_tags,source=hinges,channels=comp(2)),
               dict(file='Coupling_Beam_Peak_Deformation.out',tags=hinge_tags,source=hinges,
               channels=['slip_m','dX','dY','rX','rY','rZ'])]
        groups={k:set(g['tags']) for k,g in self.group.items() if 'tags'in g}
        groups.update(PLATE=set(r['shell_elements']['steel_plate']),SLAB=set(r['shell_elements']['slab']))
        used=defaultdict(set);counts=Counter();size=0;seen=set();values=0;bounds=0
        for item in r['native']+extra:
            name=item['file'];p=h/name
            assert p.parent==h and name not in seen
            seen.add(name)
            ids,src,ch=item['tags'],item['source'],item['channels']
            category=name.split('_')[0].upper()
            if name.startswith('Wall_Plate'):category='PLATE'
            if name.startswith('Coupling'):category='COUPLING BEAM'
            family=re.sub(r'_3\d{5}$','',p.stem)
            assert len(ids)==len(src)==len(set(ids)) and len(ch)==len(set(ch))
            assert set(ids)<=groups[category] and used[category,family].isdisjoint(ids),name
            used[category,family].update(ids)
            data=finite(np.loadtxt(p,ndmin=2))
            assert data.shape==(3,len(ids)*len(ch)),name
            size+=p.stat().st_size;values+=data.size
            lo,hi,ab=data.reshape(3,len(ids),len(ch))
            assert (lo<=hi).all()
            eq(ab,np.maximum(abs(lo),abs(hi)),rtol=2e-6)
            for j,field in enumerate(ch):
                ix=ab[:,j].argmax()
                value=lo[ix,j] if abs(lo[ix,j])>=abs(hi[ix,j]) else hi[ix,j]
                self.record('Native envelope',family,field,lo[:,j].min(),hi[:,j].max(),ids[ix],src[ix],value)
            if name=='Brace_Peak_Local_Force.out':
                self.brace_native={str(s):(-b,-a)for s,a,b in zip(src,lo[:,0],hi[:,0])}
            if '_Bar_' in name:
                # NaN denotes no threshold crossing. A recorded time is a block end, not peak time.
                ptime=p.with_name(name+'.first_time')
                v=np.loadtxt(ptime,ndmin=1)
                assert v.size==ab.size and np.all(np.isnan(v)|((v>=0)&(v<=self.time[-1]+1e-5)))
                bounds+=1
        assert seen=={p.name for p in h.glob('*.out')}
        for (cat,family),ids in used.items():
            assert ids==groups[cat],family
            counts[cat]+=1
        for cat in sorted(groups):
            self.log('Envelope '+cat,'Unique tag sets matched for every indexed family',n=counts[cat],width=len(groups[cat]))
        assert counts==Counter({**{'BEAM':29,'COLUMN':29,'WALL':33,'COUPLING BEAM':2,'PLATE':2,'SLAB':2},
                                **({'BRACE':7} if self.nb else {})}),counts
        self.stats.update(envelope_files=len(seen),envelope_values=values,envelope_bytes=size,threshold_files=bounds)
        self.log('All native files','Signed minima, maxima, absolute extrema and separate threshold markers',n=len(seen),size=size)
    def piers(self):
        u=read(self.h/'Wall_Pier_Section_Forces.json')
        assert u['samples']==self.n and len(u['cuts'])==375 and len(u['planes'])==175
        eq(u['through_s'],self.time[-1])
        data={b['pier']+'@'+format(b['z_m'],'g'):b for b in u['cuts']}
        loc=self.group['PIER']['members']
        assert len(data)==375 and set(loc)==set(data)
        def accepted(t):
            i=np.abs(self.time-t).argmin()
            eq(self.time[i],t)
        for b in u['planes']:accepted(b['peak_shear_time_s']);finite(b['shear_kN'])
        residual=0
        for i,name in enumerate(loc):
            row=data[name];when=row['peak_shear_time_s'];accepted(when)
            for ch,vals in row.items():
                if not isinstance(vals,list):continue
                lo,hi=finite(np.array(vals))
                assert lo<=hi
                v=lo if abs(lo)>=abs(hi)else hi
                self.record('All accepted extrema','Pier',ch,lo,hi,'',name,v,when if ch=='shear_kN' else '')
            for field,source in [('V_kN','shear_kN'),('V_PLATE_kN','plate_shear_kN')]:
                if ('PIER',field) in self.joint:
                    y=self.joint['PIER',field][:,i];lo,hi=row[source]
                    assert float(y.min())>=lo-1e-6*max(1,abs(lo)) and float(y.max())<=hi+1e-6*max(1,abs(hi))
            if 'at_peak_shear_kN' not in row:continue
            a=row['at_peak_shear_kN'];v=a['total']
            eq(abs(v),max(map(abs,row['shear_kN'])))
            err=abs(sum(a[q] for q in ('rc','plate','link'))-v)
            residual=max(residual,err);eq(err,0,atol=1e-6)
            for c in ('rc','plate','link'):
                lo,hi=row[c+'_shear_kN'];assert lo-1e-6<=a[c]<=hi+1e-6
            self.splits.append(dict(pier=name,elapsed_s=when,record_s=self.start+when,V_total_kN=v,
                V_RC_kN=a['rc'],V_plate_kN=a['plate'],V_link_kN=a['link'],residual_kN=err))
        self.stats.update(pier_cuts=len(loc),planes=len(u['planes']),simultaneous_shear=len(self.splits),
                          max_shear_residual_kN=residual if self.splits else '')
        self.log('Same-step total shear','Signed RC + plate + link at each pier shear peak only',
                 'CHECKED' if len(self.splits)==375 else 'UNAVAILABLE',len(self.splits),size=(self.h/'Wall_Pier_Section_Forces.json').stat().st_size)
    def braces(self,names,x):
        g=self.group['BRACE'];names0=g['members']
        assert names[1:]==[f'B{m}_{q}'for m in names0 for q in ('N_kN','extension_m')]
        y=x[:,1::2];u=x[:,2::2]
        eq(y[self.sel],self.joint['BRACE','N'],rtol=2e-6)
        saved=list(rows(self.h/'Brace_Envelopes.csv'))
        by={r['member']:r for r in saved}
        assert len(by)==len(saved)==len(names0)
        for j,m in enumerate(names0):
            lo=y[:,j].min();hi=y[:,j].max()
            eq([lo,hi],self.brace_native[m],rtol=3e-6,atol=1e-5)
            b=self.brace_by[m]
            self.braces_out.append(dict(tag=g['tags'][j],member=m,min_kN=lo,max_kN=hi,
                min_elapsed_s=self.time[y[:,j].argmin()],max_elapsed_s=self.time[y[:,j].argmax()],
                buckling_ref_kN=b['buckling_kN'],tension_ref_kN=b['yield_kN'],
                compression_ref_use=max(-lo,0)/b['buckling_kN'],tension_ref_use=max(hi,0)/b['yield_kN'],
                scope='Archived nominal references only, tension positive'))
            for v,f,unit in ((y,'N','kN'),(u,'extension','m')):
                for typ,i in [('min',v[:,j].argmin()),('max',v[:,j].argmax())]:
                    eq(v[i,j],float(by[m][f'{f}_{typ}_{unit}']),rtol=3e-6)
                    eq(self.time[i],float(by[m][f'{f}_{typ}_time_s']),rtol=3e-6)
        self.stats.update(tension_ref_exceeded=sum(z['tension_ref_use']>1 for z in self.braces_out),
            compression_ref_exceeded=sum(z['compression_ref_use']>1 for z in self.braces_out))
        self.series('BRACE','N_tension_positive_kN',y,names0,g['tags'])
        self.series('BRACE','extension_m',u,names0,g['tags'])
        self.stats.update(brace_signed='Tension positive, -local I and sampled local J agree',brace_min_kN=y.min(),brace_max_kN=y.max())
    def history(self):
        h=self.h
        for q in read(h/'Response_Recorder_Index.json')['files']:assert (h/q['name']).is_file(),q['name']
        usage()
        files={'Column_Axial_History':451,'Support_Reaction_History':193,
               'Storey_Forces_History':901,'Coupling_Beam_History':201,'Tracked_Wall_Stress_Strain':4,
               'Tracked_Frame_Moment_Curvature':6,'Base_Motion_Audit':973,
               'Building_Nonlinear_history':325,'Energy_Balance':10,'Energy_By_Member_Kind':None}
        if self.nb:files['Brace_History']=1+2*self.nb
        else:
            assert not (h/'Brace_History.csv').exists()
            self.log('Braces','No steel brace in this layout','ABSENT')
        assert set(self.r['histories'])=={q+'.csv' for q in files if q.endswith('_History')}
        for stem,width in files.items():
            f=h/(stem+'.csv');names,x=matrix(f)
            repeat=3 if stem=='Tracked_Wall_Stress_Strain' else 1
            assert x.shape[0]==self.n*repeat and (not width or x.shape[1]==width),stem
            eq(x[:,0],np.repeat(self.time,repeat),rtol=1e-8)
            if stem=='Brace_History':self.braces(names,x)
            elif stem=='Coupling_Beam_History':
                g=self.group['COUPLING BEAM']
                assert names[1:]==[f'L{m}_{q}'for m in g['members']for q in ('V_kN','slip_m')]
                for j,k in enumerate(('V_kN','slip_m')):
                    v=x[:,j+1::2]
                    eq(v[self.sel],self.joint['COUPLING BEAM',k],rtol=2e-6)
                    self.series('COUPLING BEAM',k,v,g['members'],g['tags'])
            elif stem=='Column_Axial_History':
                g=self.group['COLUMN']
                assert [n.split('_')[0][1:]for n in names[1:]]==g['members']
                # Positive in compression here, in tension in Member_History.
                eq(-x[self.sel,1:],self.joint['COLUMN','N'],rtol=2e-6,atol=1e-6)
                self.series('COLUMN','N_compression_positive_kN',x[:,1:],g['members'],g['tags'])
            elif stem=='Tracked_Wall_Stress_Strain':
                eq(x[:,1],np.tile([1,2,3],self.n))
                for j in [2,3]:
                    self.series(stem,names[j],x[:,j].reshape(self.n,3),[1,2,3])
            else:
                channels=defaultdict(list)
                for j,n in enumerate(names[1:],1):
                    ch=re.sub(r'^(Storey_|Support_|Mesh_|S|N)\d+_',r'\1',n)
                    channels[ch].append(j)
                for field,js in channels.items():
                    self.series(stem,field,x[:,js],[names[j]for j in js])
            self.log(f.name,n=len(x),width=len(names),size=f.stat().st_size)
            del x
        f=h/'Tracked_Element_Force_Displacement.csv';tr=list(rows(f))
        assert len(tr)==self.n
        eq([float(z['time_s'])for z in tr],self.time)
        local=finite(np.array([json.loads(z['local_force_vector_json'])for z in tr]))
        assert local.shape==(self.n,12)
        for field in ('axial_extension_m','axial_force_kN'):
            self.series('Tracked frame',field,finite(np.array([float(z[field])for z in tr])),[tr[0]['source_object']])
        self.log(f.name,n=len(tr),size=f.stat().st_size)
        f=h/'Concurrent_Final_Frame_Actions.csv'
        assert sha(f)==self.summary['response_artifacts_sha256'][f.name]
        tags={tag for kind in ('BEAM','COLUMN','BRACE') for tag in self.group.get(kind,{}).get('tags',[])}
        all_ends={(tag,side)for tag in tags for side in ('I','J')}
        for q in rows(f):
            all_ends.remove((int(q['element_tag']),q['end']))
            assert abs(float(q['time_s'])-self.time[-1])<1e-7
            finite([float(q[k])for k in ('N_kN','Vy_kN','Vz_kN','T_kNm','My_kNm','Mz_kNm')])
        assert not all_ends
        self.log(f.name,'Final accepted state only',n=2*len(tags),size=f.stat().st_size)
        f=h/'Member_Energy.csv'
        tags={tag for g in self.group.values()for tag in g.get('tags',[])}|set(self.r['devices'])
        for layer in ('slab','steel_plate'):tags.update(self.r['shell_elements'][layer])
        n0=len(tags)
        for q in rows(f):
            finite(float(q['energy_kJ']))
            tags.remove(int(q['element']))
        assert not tags
        self.log(f.name,n=n0,size=f.stat().st_size)
    def devices(self):
        f=self.h/'Device_Accepted_Step_History.csv'
        tags=self.r['devices']
        assert len(tags)==len(set(tags))==len(self.i['devices'])==self.nf
        if not self.nf:
            assert not f.exists() and not (self.h/'Device_Demand_Summary.csv').exists()
            self.log('FVD','No device in this layout','ABSENT')
            return
        installed=read(self.h/'Supplemental_FVD_Installation.json')
        assert installed['host_policy']=='REPLACE' and installed['installed_before_gravity']
        by={v['tag']:v for v in installed['devices']}
        assert len(installed['devices'])==len(by)==self.nf
        assert set(by)==set(tags) and by=={v['tag']:v for v in self.i['devices']}
        assert len({str(v['source_frame'])for v in by.values()})==self.nf
        assert not {str(v['source_frame'])for v in by.values()}&set(self.group.get('BRACE',{}).get('members',[]))
        assert {(v['parameters']['Cd'],v['parameters']['alpha'])for v in by.values()}=={(5200,.4)}
        vx=['relative_displacement_m','relative_velocity_m_s','signed_force_kN']
        x=np.full((self.n,self.nf,3),np.nan)
        count=Counter();flags=defaultdict(set);place={tag:j for j,tag in enumerate(tags)}
        for r in rows(f):
            tag=int(r['element_tag']);j=place[tag];i=count[tag]
            assert i<self.n and abs(float(r['time_s'])-self.time[i])<1e-8
            assert r['device_kind']==by[tag]['kind']=='FVD' and r['source_frame']==str(by[tag]['source_frame'])
            flags[tag].add(r['sign_convention'])
            x[i,j]=[float(r[q])for q in vx];count[tag]+=1
        assert all(count[tag]==self.n for tag in tags)
        finite(x)
        reports=list(rows(self.h/'Device_Demand_Summary.csv'))
        demand={int(q['element_tag']):q for q in reports}
        assert len(reports)==self.nf and set(demand)==set(by)
        hosts=[str(by[tag]['source_frame'])for tag in tags]
        for j,tag in enumerate(tags):
            report=demand[tag]
            assert int(report['samples'])==self.n and report['source_frame']==hosts[j]
            u,v,y=x[:,j].T
            eq(abs(x[:,j]).max(axis=0),[float(report[q]) for q in ('peak_displacement_m','peak_velocity_m_s','peak_force_kN')])
            power=v*y
            work=np.dot((power[:-1]+power[1:])/2,np.diff(self.time))
            eq(work,float(report['signed_force_velocity_work_kNm']))
            self.device_rows.append(dict(tag=tag,member=hosts[j],storey=by[tag]['storey'],axis=by[tag]['axis'],
                samples=self.n,min_force_kN=y.min(),max_force_kN=y.max(),terminal_travel_mm=1000*abs(u).max(),
                max_speed_m_s=abs(v).max(),signed_work_kNm=work,sign_status='|'.join(sorted(flags[tag])),
                energy_sign_approved=report['energy_sign_approved'],scope='Demand only, no piston travel inferred'))
        self.stats.update(fvd_force_kN=abs(x[:,:,2]).max(),terminal_travel_mm=1000*abs(x[:,:,0]).max(),
            fvd_sign='|'.join(sorted(set().union(*flags.values()))))
        for j,k in enumerate(vx):self.series('FVD',k,x[:,:,j],hosts,tags,'Raw sign, demand only')
        self.log(f.name,'Signed history read, work and extrema matched. Sign and axis require independent confirmation',
                 'SIGN OPEN',self.n*self.nf,13,f.stat().st_size)
    def run(self,dest):
        if dest.exists() or self.root.resolve() in dest.resolve().parents:
            raise ValueError('Use a fresh output folder outside the case')
        self.gate()
        errors=[]
        for fn in (self.catalog,self.members,self.native,self.piers,self.history,self.devices):
            try:fn()
            except (AssertionError,ValueError,KeyError,OSError,IndexError,AttributeError,TypeError)as exc:
                import traceback
                line=traceback.extract_tb(exc.__traceback__)[-1]
                errors.append(fn.__name__)
                self.log(fn.__name__,f'{line.lineno} {line.line} {str(exc)[:250]}','ERROR')
        if not errors:
            self.stats['status']='COVERAGE OPEN' if any(r['status'] in ('UNAVAILABLE','PARTIAL','SIGN OPEN')for r in self.cover)else 'INVENTORY CHECKED'
        self.stats.update(peak_channels=len(self.peaks),errors=' '.join(errors))
        dest.mkdir(parents=True)
        write(dest/'Coverage.csv',self.cover)
        if not errors:
            write(dest/'Channels.csv',list(self.peaks.values()))
            if self.splits:write(dest/'Pier.csv',self.splits)
            if self.braces_out:write(dest/'Braces.csv',self.braces_out)
            if self.device_rows:write(dest/'Devices.csv',self.device_rows)
        write(dest/'Summary.csv',[self.stats])
        print(dest,self.stats['status'],self.stats['accepted_states'],'states',len(self.peaks),'extrema',errors)
        return 2 if errors else 0
if __name__=='__main__':
    if len(sys.argv)!=3:raise SystemExit('audit_channels.py CASE_XY_DIR NEW_DEST')
    raise SystemExit(Audit(case_folder(Path(sys.argv[1]))).run(Path(sys.argv[2])))
