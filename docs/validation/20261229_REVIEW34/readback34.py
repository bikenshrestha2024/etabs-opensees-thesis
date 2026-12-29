"""Stream published assets without writing local copies or controlling the publisher."""
from pathlib import Path
import sys,os,json,hashlib,datetime,requests,psutil,time
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
here=Path(__file__).resolve().parent
build=here.parent/'Depth650_4000/Build'
read=lambda p:json.loads(p.read_bytes())
if not __debug__:raise RuntimeError('Assertions required')
for layout in sys.argv[1:]:
    assert layout in ('M1','M5','M2')
    n_digest,dir_tag=('07_','_Chi-Chi_XY_') if layout=='M5' else ('04_','_Chi-Chi_YX_')
    label='window_'+n_digest+layout
    tag=n_digest+layout+dir_tag+'reports.json'
    for n in range(100):
        if (build/'Verified'/(label+'.json')).is_file():break
        time.sleep(10)
    def verify(rec):
        url=rec['url']
        assert url.startswith('https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/')
        name=url.rsplit('/',1)[1]
        assert name==label+'.zip' or (name.startswith(n_digest+layout+dir_tag+'Results_')and name.endswith(('.docx','.xlsx')))
        out=here/(name+'.verified.json')
        if not out.exists():
            for i in range(3):
                count=0;digest=hashlib.sha256()
                try:
                    with requests.get(url,stream=True,timeout=(20,180)) as r:
                        r.raise_for_status()
                        for block in r.iter_content(512*1024):
                            count+=len(block);digest.update(block)
                    assert (count,digest.hexdigest())==(rec['bytes'],rec['sha256'])
                    break
                except requests.RequestException:
                    if i==2:raise
                    time.sleep(8)
            with out.open('x',encoding='utf8') as f:json.dump(dict(url=url,bytes=count,sha256=digest.hexdigest(),read_back_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),f,indent=2)
        assert all(rec[k]==read(out)[k] for k in ('url','bytes','sha256'))
        print(name,rec['bytes'],rec['sha256'],flush=True)
    verify(read(build/'Verified'/(label+'.json')))
    for n in range(70):
        if (build/'Verified'/tag).is_file():break
        time.sleep(10)
    assets=read(build/'Verified'/tag)
    assert len(assets)==2
    for rec in assets:verify(rec)
