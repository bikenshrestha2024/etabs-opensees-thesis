"""Archive the two assignment snapshots once with the workstation path tokenized."""
import hashlib, io, json, os, csv, gzip, re, sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from pathlib import Path
from member_pair import sha,read,save,x,base,root
if not __debug__:raise RuntimeError("Run with assertions enabled")
def bundle(target,items):
    buffer=io.BytesIO()
    with ZipFile(buffer,'w')as archive:
        for key,value in items.items():
            assert not re.search(rb'[a-z]:[\\/]|Authorization:|oauth_token|github_pat_|ghp_|private key|/Users/',value,re.I),key
            archive.writestr(ZipInfo(key),value,compress_type=ZIP_DEFLATED,compresslevel=6)
    if target.exists():assert target.read_bytes()==buffer.getvalue()
    else:
        with target.open('xb')as fp:fp.write(buffer.getvalue())
    with ZipFile(target)as z:assert z.testzip()is None and {k:z.read(k)for k in z.namelist()}==items
def build():
    pairs=read(x/'BuildPair/v1/Summary.csv')
    ifc=read(x/'IFC46.csv')
    loc=json.dumps(str(root.parent))[1:-1].encode()
    files={}; drawings={}; result=[]
    for r,q in zip(pairs,ifc,strict=True):
        n=r['variant']
        assert n==q['trial'] and r['parent']==q['parent_model_sha256']
        assert r['receiver_sha256']==q['receiver_sha256']==sha(base/'Receivers.csv')
        assert r['brace_sha256']==q['braces_sha256']==sha(base/(n+'Braces.csv'))
        geom=x/'Coordination'/q['file']
        assert q['sha256']==sha(geom)
        drawings[geom.name]=geom.read_bytes()
        for k,role in [('Config','config'),('Data','model')]:
            p=x/'BuildPair/v1'/n/'Cases/M5'/('OpenSees_Complete_Model_'+k+'_V118.json')
            assert sha(p)==r[role+'_sha256']
            raw=p.read_bytes()
            count=raw.count(loc)
            assert count==(3 if role=='config' else 0)
            entry=n+'/'+p.name
            normalized=raw.replace(loc,b'${WORKSPACE}')
            assert normalized.replace(b'${WORKSPACE}',loc)==raw
            files[entry]=normalized
            result.append(dict(variant=n,file=entry,role=role,sha256=hashlib.sha256(normalized).hexdigest(),source_sha256=sha(p),substitutions=count))
    bundle(x/'Pair46_IFC.zip',drawings)
    bundle(x/'Pair46_Models.zip',files)
    save(x/'Pair46_Files.csv',result)
if __name__=='__main__':build()
