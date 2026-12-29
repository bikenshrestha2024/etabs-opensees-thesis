"""Run from the repository root against the sibling Study39 working data."""
from review39_common import *

# Build the comparison geometry. No analysis action, queue interface or dispatch.
lib=repo/'docs/validation/20261229_TAPER28/Study28/Preview50/Build'
engine=root/'Engine'
def prepare(cfg):
    path=Path('components/model/common_sections.py')
    orig=src/'Engine'
    assert sha(orig/path)=='c73c9e4e360a060fe65a21f8aa466126b11f26a2061a3dc02a9c0b3a205da9fc'
    widths={k:v for k,v in cfg['beam_widths_mm'].items()if v>=1168}
    assert len(widths)==56
    text=(orig/path).read_text('utf8')
    for a,b in [('CURRENT_STUDY = "TrialF"','CURRENT_STUDY = "U55R39"'),
        ('"Beam 1250*1250": 1.5625','"Beam 1250*1250": 1.5625, "Beam 1168*1168": 1.168**2, "Beam 1175*1175": 1.175**2'),
        ('TRIAL_SPANS = frozenset',f'REQUIRED = {widths!r}\nTRIAL_SPANS = frozenset'),
        ('[55,55,50,45,40]+[36]*20','[55]*25'),
        ('PLATE = .036','PLATE = .055'), ('"wall_plate_mm") != 36.', '"wall_plate_mm") != 55.'),
        ('("SHEAR WALL", PLATE): 2560, ("SHEAR WALL", .04): 128, ("SHEAR WALL", .045): 128, ("SHEAR WALL", .05): 128, ("SHEAR WALL", .055): 256','("SHEAR WALL", PLATE): 3200'),
        ('56 specific 1250 mm','56 specific square section')]:
        assert text.count(a)==1,a
        text=text.replace(a,b)
    assert text.count('(1250,) if key in TRIAL_SPANS')==2
    text=text.replace('(1250,) if key in TRIAL_SPANS','(REQUIRED[key],) if key in TRIAL_SPANS')
    if not engine.exists():
        shutil.copytree(orig,engine,ignore=shutil.ignore_patterns('__pycache__','*.pyc','.pytest_cache'))
        (engine/path).write_text(text,'utf8',newline='\n')
    assert (engine/path).read_text('utf8')==text
    for f in orig.rglob('*.py'):
        if f.relative_to(orig)!=path:assert sha(engine/f.relative_to(orig))==sha(f)
    register=Path("docs/ground_motions/seismomatch_20261104/matched_component_register.csv")
    if not (engine/register).exists():
        (engine/register).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(repo/register,engine/register)
    assert sha(engine/register)==sha(repo/register)
    grav=(lib/'gravity.py').read_text('utf8')
    assert grav.count('{36.,40.,45.,50.,55.}')==1
    emit(root/'Build/gravity39.py',grav.replace('{36.,40.,45.,50.,55.}','{55.}'))
def assemble(name,cfg,rc):
    os.chdir(engine)
    sys.path[:0]=[str(engine),str(root/'Build'),str(lib),str(repo)]
    import generate as g
    import gravity39
    from components.ui import opensees_studio_inputs as ui
    assert Path(g.CS.__file__).resolve().is_relative_to(engine)
    g.CS._widths(cfg)
    base=src/'Cases'/name
    dest=root/'Cases'/name
    resume=dest.exists()
    if resume:
        assert (dest/model).is_file() and read(dest/cfgfile)==read(root/'Inputs'/name/cfgfile)
        assert not (root/'Build'/('Built'+name+'.json')).exists()
        L=g.L
    else:
        dest.mkdir(exist_ok=False,parents=True)
        L=g.L
        for fn in (L.METADATA,L.ASSIGNMENTS,L.MATERIALS,L.TOPOLOGY,L.LOADS):
            if (base/fn).is_file():shutil.copyfile(base/fn,dest/fn)
        shutil.copyfile(root/'Inputs'/name/cfgfile,dest/cfgfile)
        _,rep=g.prepare_complete_export(dest)
        if not rep.get('elastic_assembled'):raise ValueError(str(rep.get('assembly_errors'))[:1000])
    assert read(dest/cfgfile)==cfg
    mi=sha(dest/model)
    data=read(dest/model)
    assert mi!=rc['model_sha256'] and data['config_sha256']==sha(dest/cfgfile)
    assert g.geometry_sha256(data)==rc['geometry']
    receipt=read(base/L.RECEIPT)
    receipt.update(model_sha256=mi,trial_parent=rc['model_sha256'])
    if resume:assert read(dest/L.RECEIPT)==receipt
    else:g.atomic_json(dest/L.RECEIPT,receipt)
    (dest/g.FOLDER).mkdir(exist_ok=True,parents=True)
    if resume:assert read(dest/g.FOLDER/g.SITE)==g.study_site_values(base)
    else:g.atomic_json(dest/g.FOLDER/g.SITE,g.study_site_values(base))
    if resume:assert rc['FVD']==0
    devices=g.verifydevices(base,dest,rc['model_sha256'],data,cfg,mi)
    assert len(devices)==rc['FVD'] and all(d['parameters']==design for d in devices)
    if devices:
        fl=g.dh.review_path(dest,mi);nom=read(fl);nom['scope']='U55R39 isolated comparison only. Replace nominated hosts.';g.atomic_json(fl,nom)
    assert collections.Counter(v[0]for v in g.wp.of_piers(data,mi).values())=={55.:225}
    assert collections.Counter((s['category'],s['properties'].get('steel_plate_m'))for s in data['shells'])=={('SHEAR WALL',.055):3200,('SHEAR WALL',None):200,('FLOOR',None):7000}
    for s in data['shells']:
        if s['category']=='SHEAR WALL':assert s['properties']['thickness']==.6
    g.CS._check_inventory(dest,data,[v['source_frame'] for v in devices],cfg)
    for f in data['frames']:
        if f['category']=='BRACE' and f['properties'].get('round_m')==[.4064,.02]:assert f['properties']['E']==200000000
    del data
    case=g.load_case(dest)
    r=gravity39.inspect(case)
    assert r['plated_piers']==225
    source=next(j for j in jobs if j['layout']==name)
    rcdir=p.resolve() if p.is_absolute()else repo/p
    path=rcdir/'Cases'/name/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/source['baseline_run']/'Nonlinear_RC_Config.json'
    ui.link_registered_motions(case,Path(read(path)['x_path']).parent)
    links=ui._linked_motions(case)
    assert len(links)==16
    for j in jobs:
        if j['layout']==name:
            expected=read(root/'Inputs'/name/(j['plan']['event'].replace(' ','')+'.json'))['match']
            assert [k['content_hash'] for k in links if k['event']==expected['event']]==[expected['A'],expected['B']]
    r.update(layout=name,parent=rc['model_sha256'],model_sha256=mi,config_sha256=sha(dest/cfgfile),CHS=rc['CHS'],FVD=len(devices),delta_kN=r['dead_kN']-rc['dead_kN'],linked=len(links),stage='ASSEMBLED ONLY')
    emit(root/'Build'/('Built'+name+'.json'),r)
    print(name,r['delta_kN'],mi,flush=True)
if __name__=='__main__':
    name=sys.argv[1]
    assert name in names and root.is_relative_to(study)
    cfg,rc=config(name)
    assert read(root/'Inputs'/name/cfgfile)==cfg
    prepare(cfg)
    if psutil.virtual_memory().available<2.1*2**30 or shutil.disk_usage(root).free<12*2**30:raise SystemExit('Waiting for export resources')
    assemble(name,cfg,rc)
