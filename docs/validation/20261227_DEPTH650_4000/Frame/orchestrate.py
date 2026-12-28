"""Stream newly computed actions through RC design. Run once from project root."""
from run import configure,design,report_pulls,HERE,STUDY,f
from unittest.mock import patch
import audit,corner,direct,envelope,time,gc,argparse,json,traceback

def ready(name):
    m=f.register(STUDY,name)['model_sha256']
    records=sorted((STUDY/name).glob("09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json"))
    if not records:return False
    try:
        rec=json.loads(records[-1].read_bytes())
    except (json.JSONDecodeError, PermissionError):
        return False  # writer has not yet finished its next status record

    assert rec['model_sha256']==m
    assert len(rec['jobs'])==13
    states={j['key']:j['status']for j in rec['jobs']}
    need=('GRAVITY','LOAD_PATH','IS_INITIAL','COMBINATIONS_ULS','COMBINATIONS_SLS')
    assert not any(states[k]=='FAILED'for k in need),states
    if not all(states[k]=='DONE' for k in need):return False
    assert len(f.rd.design_folders(STUDY/name,m))==49
    return True

def write_sources(folder,geom,sources):
    f.save(folder/'Geometry.csv',geom)
    f.save(folder/'Inputs/Sources.csv',sources)

def design_set(folder,name,parts,sources,base=False):
    print('Checking',folder.name,name,flush=True)
    branch=folder/name
    design(parts,branch,sources)
    result=audit.audit(branch,base)
    print('Checked',folder.name,name,result,flush=True)
    gc.collect()
    return result

def run(wait):
    configure()
    register=HERE.parent/'Build'/'SourceWeights.csv'
    until=time.monotonic()+1200.
    while not register.exists():
        if not wait or time.monotonic()>until:raise RuntimeError('Missing fresh load register')
        time.sleep(4)
    geometry=f.inputs(STUDY,f.LAYOUTS)
    common=HERE/'Common'
    source_dir=common/'Inputs'
    cases={}
    pending=list(f.LAYOUTS)
    start=time.monotonic()
    while pending:
        name=next((k for k in pending if ready(k)),None)
        if name is None:
            if not wait or time.monotonic()-start>5400:raise RuntimeError('Not solved '+str(pending))
            time.sleep(7)
            continue
        parts=f.gather(STUDY,[name],source_dir)
        item,=audit.read(source_dir,'Sources')
        cases[name]=(parts[name],item)
        pending.remove(name)
        if name=='M0':
            base=HERE/'Base'
            (base/'Inputs').mkdir(exist_ok=True,parents=True)
            f.save(base/'Geometry.csv',[geometry[0]])
            import shutil
            shutil.copy2(source_dir/'M0_quarter.npz',base/'Inputs/M0_quarter.npz')
            write_sources(base,[geometry[0]],[item])
            r=design_set(base,'Direct',parts,[item],True)
            f.save(base/'Audit.csv',[r])
        print('Remaining case actions',pending,flush=True)
    parts={k:cases[k][0] for k in f.LAYOUTS}
    sources=[cases[k][1] for k in f.LAYOUTS]
    write_sources(common,geometry,sources)
    report_pulls(parts,common)
    # Screen the common direct and upper-reaction routes independently.
    basic=[design_set(common,'Direct',parts,sources)]
    f.save(common/'Audit.csv',basic)
    alternatives(common,parts,sources,basic,geometry)

def resume():
    from families import replay
    from components.nonlinear_time_history import wall_steel_plates
    configure()
    geometry=f.inputs(STUDY,f.LAYOUTS)
    common=HERE/'Common'
    branch=common/'Direct'
    sources=audit.read(branch,'Sources')
    assert len(sources)==7 and sources==audit.read(common/'Inputs','Sources')
    basic=[audit.audit(branch,False)]
    parts={}
    for item in sources:
        name=item['layout']
        p,a,m=replay(name,item,branch)
        pairs=[j for j,v in enumerate(a.names) if v.startswith('ESM_ULS_')]*2
        assert len(pairs)==16
        a.wall_g=f.np.concatenate((a.wall_g,a.wall_g[pairs]))
        a.wall_e=f.np.concatenate((a.wall_e,f.np.zeros_like(a.wall_e[pairs])))
        a.plates=wall_steel_plates.of_piers(p,item['model_sha256'])
        a.pulls=f.rd.brace_pulls(p,m)
        # Model identity, plate assignment and the complete signed actions
        # were checked above. Discard load provenance before the next parse.
        core={k:p[k] for k in ('frames','nodes','shells','supports')}
        parts[name]=f.cm.Part(core,a,m)
        print("Reused signed actions",name,flush=True)
    alternatives(common,parts,sources,basic,geometry)

def alternatives(common,parts,sources,basic,geometry):
    source_dir=common/'Inputs'
    alt=HERE/'Corner25'
    alt.mkdir(exist_ok=True)
    (alt/'Inputs').mkdir(exist_ok=True)
    # Use one physical quarter-frame archive. Windows may prohibit hard links.
    for item in sources:
        assert f.sha(source_dir/(item['layout']+'_quarter.npz'))==item['quarter_sha256']
    write_sources(alt,geometry,sources)
    # First check the prescribed adjacent-member amplification. The yield-capped
    # comparison cannot be used to close an uncapped flag.
    basic.append(design_set(common,'AnnexB',parts,sources))
    f.save(common/'Audit.csv',basic)
    # Recheck the uncapped branch with the detailed wall-corner alternative
    # before launching the ancillary capped sensitivity.
    import redetail
    redetail.finish(common,parts,sources,basic,geometry)
    result=[];links=[];failures=[]
    for k in ('DirectPull','YieldCap'):
        try:
            with patch.object(direct,'route',corner.route):
                r=design_set(alt,k,parts,sources)
            corner.detail(alt/k)
            links.append(envelope.check(alt/k))
            result.append(r)
            f.save(alt/'LinkSummary.csv',links)
            f.save(alt/'Audit.csv',result)
        except Exception:
            traceback.print_exc()
            failures.append(k)
    if failures:raise RuntimeError('Unresolved '+str(failures))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--wait',action='store_true')
    parser.add_argument('--resume', action='store_true')
    args=parser.parse_args()
    if args.resume:resume()
    else:run(args.wait)
