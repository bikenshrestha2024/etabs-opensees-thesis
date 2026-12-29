"""Merge one or more verified Kocaeli extraction folders into a new snapshot.

Usage from repository root: merge.py <review-folder> <new-name> <input-name> [...] [--require-release].
Only the three reviewed history tables are cumulative. Other tables cover the explicit additions.
No solver, network, dispatch, copy of a history, or write into a previous review.
"""
import argparse
import csv
import gzip
import io
import json
from pathlib import Path
import re
import sys
sys.dont_write_bytecode=True
from verify import rows, sha, verify, near


def one(seq):
    r,=seq
    return r


def load(f):
    return json.loads(f.read_bytes())


def encode(values, columns=None, header=True):
    buf=io.StringIO(newline='')
    writer=csv.DictWriter(buf,fieldnames=columns or list(values[0]),lineterminator='\n')
    if header:writer.writeheader()
    writer.writerows(values)
    return buf.getvalue().encode('utf8')


def files(parent,name):
    p=Path(name)
    if p.parent==Path('.'):
        p=parent/p
    p=p.absolute()
    assert p.resolve()==p and p.parent==parent,p
    return p


def merge(prior,target,inputs,strict):
    repo=Path.cwd()
    parent=repo.parent/'outputs/Study42/Acquisition'
    assert parent.is_dir() and parent.resolve()==parent
    previous=Path(prior).resolve(strict=True)
    root=files(parent,target)
    assert not root.exists() and previous.is_dir()
    folders=[files(parent,x)for x in inputs]
    assert len(set(folders))==len(folders) and previous not in folders
    cumulative=['Sources','Windows','ReviewChecks']
    if previous.is_relative_to(repo/'REPORTS'):
        index=rows(repo/'REPORTS/INDEX.csv')
        for n in cumulative:
            file=previous/(n+'.csv')
            name=file.relative_to(repo/'REPORTS').as_posix()
            assert one(r for r in index if r['file']==name)['sha256']==sha(file)
    else:
        verify(previous)
    old={n:rows(previous/(n+'.csv'))for n in cumulative}
    assert set(r['run']for r in old['Sources'])==set(r['run']for r in old['Windows'])
    assert all(x['archive_sha256'] and x['archive_url'] for x in old['Windows'])
    seen={(r['layout'],r['earthquake'],r['direction'],r['part'])for r in old['Windows']}
    assert len(seen)==len(old['Windows'])
    add={n:[] for n in cumulative}
    delta={n:[]for n in ('NewChecks','BeamPeaks','BeamSources','BeamWindows','CaseStoreys','Coverage',
                          'Crosscheck','Governing','Motion','PeakLedger','Solver','BeamStrains','SignedPeaks')}
    zipped={'BeamStrains','SignedPeaks'}
    receipts=[]
    for folder in folders:
        extra=verify(folder)
        w=one(extra['Windows'])
        src=one(extra['Sources'])
        key=tuple(w[k]for k in ('layout','earthquake','direction','part'))
        assert key not in seen,('Duplicate',key)
        seen.add(key)
        layout,event,axis,part=key
        assert event=='Kocaeli' and part=='1'
        assert {z['model_sha256']for z in old['Windows'] if z['layout']==layout}=={w['model_sha256']}
        for n in cumulative:add[n].extend(extra[n])
        for n in delta:
            data=rows(folder/(n+'.csv'+('.gz' if n in zipped else '')))
            if n=='Motion':
                m=one(data)
                data=[dict(layout=layout,run=w['run'],**m)]
            assert not delta[n] or all(set(row)==set(delta[n][0]) for row in data)
            delta[n].extend(data)
        rank={'XY':'05','YX':'10'}[axis]
        code=f'window_{rank}_{layout}'
        verified=repo.parent/'outputs/Depth650_4000/Build/Verified'
        r=verified/(code+'.json')
        docs=verified/f'{rank}_{layout}_Kocaeli_{axis}_reports.json'
        complete=r.is_file() and docs.is_file()
        if strict:assert complete,('Missing release receipts',code)
        if complete:
            asset=load(r)
            assert asset['name']==code+'.zip' and asset['kind']=='window'
            assert asset['model']==src['model_sha256'] and asset['member_sha256']==src['member_sha256']
            assert asset['states']==int(src['accepted_states']) and asset['event']==event and asset['axis']==axis
            near(asset['accepted_s'],float(src['end_s'])-float(src['start_s']))
            assert w['archive_sha256'] in ('',asset['sha256']) and w['archive_url'] in ('',asset['url'])
            w['archive_sha256']=src['archive_sha256']=asset['sha256']
            w['archive_url']=asset['url']
            items=[dict(kind='Window ZIP',**{k:asset[k]for k in ('url','bytes','sha256')})]+load(docs)
            assert len(items)==3 and {i['kind']for i in items}=={'Window ZIP','Excel workbook','Word report'}
            for item in items:
                assert item['url'].startswith('https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/')
                assert int(item['bytes'])>0 and re.fullmatch('[a-f0-9]{64}',item['sha256'])
                if item['kind']!='Window ZIP':
                    assert item['url'].split('/')[-1].startswith(f'{rank}_{layout}_Kocaeli_{axis}_')
                receipts.append(dict(layout=layout,orientation=axis,**item))
        delta['Solver'][-1]['archive_verified']=str(complete)
    assert len({x['url']for x in receipts})==len(receipts)
    assert delta['NewChecks']==add['ReviewChecks']
    root.mkdir()
    def put(name,data):
        with (root/name).open('xb')as stream:stream.write(data)
    frozen=[]
    for n in cumulative:
        f=previous/(n+'.csv')
        raw=f.read_bytes()
        extra=add[n]
        fields=list(old[n][0])
        assert raw.endswith(b'\n') and all(set(row)==set(fields)for row in extra)
        put(f.name,raw+encode(extra,fields,False))
        assert rows(root/f.name)==old[n]+extra
        frozen.append(dict(file=f.name,previous_rows=len(old[n]),added=len(extra),total=len(old[n])+len(extra),
                           preserved_bytes=len(raw),preserved_sha256=sha(f),verified_prefix=True))
    put('Preserved.csv',encode(frozen))
    if receipts:put('Receipts.csv',encode(receipts))
    for n,vals in delta.items():
        if n in zipped:
            put(n+'.csv.gz',gzip.compress(encode(vals),compresslevel=5 if n=='BeamStrains'else 9,mtime=0))
        else:
            put(n+'.csv',encode(vals))
    storeys=[]
    for z in range(1,26):
        cuts=[r for r in delta['SignedPeaks']if int(r['storey'])==z]
        assert len(cuts)==15*len(folders)
        row=dict(storey=z)
        for metric in ('whole36','web36','ref36','ref55'):
            win=max(cuts,key=lambda r:float(r[metric]))
            row[metric]=win[metric]
            row[metric+'_case']=' '.join(win[k]for k in ('layout','event','axis','cut'))
        for metric in ('whole36','ref36','ref55'):
            row[metric+'_over']=sum(float(r[metric])>1 for r in cuts)
        storeys.append(row)
    put('Storeys.csv',encode(storeys))
    put('Evidence.csv',encode([dict(file=f.name,bytes=f.stat().st_size,sha256=sha(f)) for f in sorted(root.iterdir())]))
    verify(root)
    print('Merged',len(folders),'new windows,',len(seen),'total,',len(old['ReviewChecks'])+len(delta['NewChecks']),
          'reviewed rows and',len(receipts),'verified asset records.')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('prior',type=Path)
    ap.add_argument('target')
    ap.add_argument('inputs',nargs='+')
    ap.add_argument('--require-release',action='store_true')
    a=ap.parse_args()
    merge(a.prior,a.target,a.inputs,a.require_release)
