"""Idle, frozen P36 readback extension. Run from the repository with argument 36 or 37."""
import os,sys,hashlib,csv,gzip,json,subprocess,shutil,psutil
from pathlib import Path
if not __debug__:raise RuntimeError('Assertions required')
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
for k in ['MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[k]='1'
os.environ['MKL_THREADING_LAYER']='SEQUENTIAL'
os.environ['PYTHONDONTWRITEBYTECODE']='1'
repo=Path.cwd()
out=repo.parent/'outputs'
root=out/'Study34'
assert (repo/'components/ui/member_checks.py').is_file()
n=int(sys.argv[1])
assert n in (36,37)
prior,nxt,label,tag={36:('Study34','Study34B','window_04_M1','04_M1_Chi-Chi_YX'),37:('Study34B','Study34C','window_07_M5','07_M5_Chi-Chi_XY')}[n]
old=out/prior
new=out/nxt
P=new/'P36'
W=new/'WallStudy'
get=lambda f:json.loads(f.read_bytes())
def rows(f):
 with f.open('r',encoding='utf-8-sig',newline='')as stream:return list(csv.DictReader(stream))
def sha(f):
 with f.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def put(f,data):
 with f.open('x',encoding='utf8',newline='')as stream:
  w=csv.DictWriter(stream,lineterminator='\n',fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def prog(f,changes):
 data=(root/f).read_text('utf8')
 for t,r in changes:
  assert t in data,(f,t)
  data=data.replace(t,r)
 with (new/f).open('x',encoding='utf8')as file:file.write(data)
def run(f, *args):
 subprocess.run([sys.executable,'-B',str(f),*args],check=True,cwd=repo)
# Require committed copies, local publication and three independent readback receipts.
build=out/'Depth650_4000/Build'
pub=repo/'docs/validation/20261227_DEPTH650_4000'
card=get(pub/'Build/Published'/(label+'.json'))
assert card==get(build/'Published'/(label+'.json'))
a=card['archive']
assert get(pub/'QuickResults/Runs'/tag/'Values.json')['model_sha256']==a['model']
assets=get(build/'Verified'/(tag+'_reports.json'))
assert len(assets)==2
for obj in [a,*assets]:
 name=obj['url'].split('/')[-1]+'.verified.json'
 reports=[loc/name for loc in (root,out/'Study34B') if (loc/name).is_file()]
 assert reports and all(all(get(r)[k]==obj[k]for k in ('sha256','bytes','url'))for r in reports)
print(n,tag,a['sha256'],'verified',flush=True)
base=rows(old/'P36/Frozen.csv')
assert len(base)==n-1 and label not in {r['label']for r in base}
checks=get(old/'P36/Checksums.json')
assert checks['windows']==n-1 and checks['published']==n-1 and all(sha(old/'P36'/name)==val for name,val in checks['sha256'].items())
base.append(dict(layout=card['layout'],earthquake=a['event'],direction=a['axis'],part=card['plan']['peak_part'],archive_sha256=a['sha256'],model_sha256=a['model'],label=label))
if n==37:new.mkdir()
P.mkdir();W.mkdir()
put(P/'Frozen.csv',base)
for f in ['assemble.py','beam_strains.py','member_checks.py','LinearChecks.csv','M6_Loma_Prieta_Axial_replay.csv','WallM5.csv','WallSamples.csv']:
 shutil.copy2(root/'P36'/f,P/f)
prog('P36/refresh.py',[('Study22/P36',prior+'/P36'),('=="Study34"',f'=="{nxt}"'),('33-window',str(n-1)+'-window'),('len(old)==33',f'len(old)=={n-1}'),('len(frozen)==35',f'len(frozen)=={n}')])
prog('collect34.py',[])
# Read prior composite summaries and prior wall sensitivity tables from the verified working set.
archive="repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_30'"
prog('WallStudy/wall30.py',[(archive,f"out/'{prior}/Composite'"), ("previous=rows(archive/'Windows.csv')","previous=rows(archive.parent/'Progress/Windows.csv')"),('Study30/WallStudy',prior+'/WallStudy'),("archive/'CompositeCuts.csv'","archive/'Cuts.csv'"),("archive/'CompositeWindows.csv'","archive/'Windows.csv'"),('len(base)==33',f'len(base)=={n-1}'),('33 archived',str(n-1)+' archived'),('Study34/WallStudy/wall30.py',nxt+'/WallStudy/wall30.py')])
prog('WallStudy/envelope30.py',[("here.parents[1].parent/'kobe-y-drift-nltha-speed/REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_30'",f"here.parents[1]/'{prior}/WallStudy'"),('len(base)==27',f'len(base)=={n-7}')])
prog('WallStudy/grade30.py',[])
# Reuse previously checked cut bounds and summaries; verify every old bound against each matching cut.
pre="""cache=base.parents[1]/'PREVIOUS/WallStudy'
    prior=defaultdict(list)
    oldsrc={r['run']:r for r in rows(cache/'CutSources.csv')}
    oldwin={r['run']:r for r in rows(cache/'WindowBounds.csv')}
    for r in json.loads(gzip.decompress((cache/'AllStepBounds.json.gz').read_bytes())):prior[r['run']].append(r)
    assert prior.keys()==oldsrc.keys()==oldwin.keys() and len(prior)+1==len(cases)
    for c in cases:
        name=c['run']; d=folder(c)
        if name in prior:
            assert oldsrc[name]['model_sha256']==c['model_sha256'] and len(prior[name])==375
            for t in prior[name]:
                j=index.pop((name,t['pier'],t['z_m']))
                same(t['total_abs_kN'],j['all_step_total_abs_kN']);same(t['V_abs_kN'],j['all_step_plate_abs_kN']);same(t['P36_whole'],j['screen_ratio'])
            oldwin[name]['with_NMV']=int(oldwin[name]['with_NMV'])
            bounds.append(oldwin[name]);sources.append(oldsrc[name]);cuts.extend(prior[name])
            continue""".replace('PREVIOUS',prior)
prog('WallStudy/bounds30.py',[("for c in cases:\n        name=c['run']; d=folder(c)",pre)])
# Revalidate earlier sampled traces by digest. Open raw member histories only for the added record.
sync="""cache=here.parents[1]/'PREVIOUS/WallStudy'
summary=rows(cache/'PlateCoincidence.csv')
traces=decoded(cache/'PlateSamples.json.gz')
oldcases={r['run']for r in old}
for r in summary:
    for k in ('upper_345','upper_335','sample_345','sample_335'):r[k]=float(r[k])
assert {key(r):r['trace_sha256']for r in summary}=={key(r):r['sha256']for r in traces}
for name,items in checks.items():
    if name in oldcases:
        assert {key(r)for r in items}=={key(r)for r in summary if r['run']==name}
        continue""".replace('PREVIOUS',prior)
prog('WallStudy/sync30.py',[("repo/'docs/validation/20261229_REVIEW30/AllStepBounds.json.gz'",f"here.parents[1]/'{prior}/WallStudy/AllStepBounds.json.gz'"),("len(old)==12375",f"len(old)=={375*(n-1)}"),("summary=[]\ntraces=[]\nfor name,items in checks.items():",sync)])
run(P/'refresh.py')
run(P/'refresh.py','--receipts')
run(new/'collect34.py')
run(W/'wall30.py')
for f in ['P36/Windows.csv','P36/MethodChecks.csv','P36/Raw.csv','P36/BeamPeaks.csv','P36/BeamWindows.csv','P36/BeamSources.csv','Progress/Response.csv','Composite/Windows.csv','Composite/Cuts.csv','WallStudy/WallTrial.csv','WallStudy/WallSources.csv','WallStudy/WallCuts.csv','WallStudy/WallRC.csv','WallStudy/WallSensitivity.csv','WallStudy/PlateCoincidence.csv','WallStudy/CutSources.csv','WallStudy/WindowBounds.csv']:
 v=rows(new/f)
 assert {tuple(r.values())for r in rows(old/f)}<={tuple(r.values())for r in v},f
 print(f,len(v),flush=True)
print('All frozen evidence retained')

