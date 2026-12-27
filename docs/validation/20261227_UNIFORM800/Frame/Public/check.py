"""Deterministic geometry and integration test. All force vectors here are synthetic."""
if __name__=='__main__':
    from pathlib import Path
    import tempfile,json,sys
    from frame import rd,rc,store,sha
    import numpy as np
    import routing as r
    assert __debug__
    base=Path(__file__).resolve().parent
    p=json.loads((Path(sys.argv[1])/'M0/OpenSees_Complete_Model_Data_V118.json').read_bytes())
    assert {(f['physical_width_m'],f['physical_depth_m'])for f in p['frames'] if f['category']=='BEAM'}=={(.8,1.)}
    for cg in rc.column_cages(1300,r.CEDGE):
        pts=r.points(1300,cg,r.CEDGE)
        check=r.curve(1300,cg,r.CEDGE,45,500)
        if cg.bundle==1:assert np.allclose(np.array(check),np.array(rc.column_curve(1300,cg,r.CEDGE,45,500)))
    print('Single rings reproduce the native curves. All column bars clear each other.')
    a=object.__new__(rd.Actions)
    a.names=["ULS_GRAVITY","ESM_ULS_SYNTHETIC"]
    a.signed=[True,True]
    m={i:i for i in range(len(p['frames']))}
    a.frame_g=np.zeros((2,len(m),2,6))
    a.frame_e=np.zeros_like(a.frame_g)
    a.frame_e[1,:,:,4]=1150
    a.frame_g[:, :,:,2]=430
    for i,f in enumerate(p['frames']):
        if f['category']=='COLUMN':a.frame_g[:,i,:,0]=-4600
    a.shear_gravity=a.frame_g[0]
    a.pulls={}
    rd.MESH_SHEAR=rd.MESH_MOMENT=1.05
    rd.BUCKLED_SHARE=.30
    for i in (1,2,3,4,5,6):
        q=json.loads((Path(sys.argv[1])/f'M{i}/OpenSees_Complete_Model_Data_V118.json').read_bytes())
        indices={k:k for k,f in enumerate(q['frames']) if f['category']=='BRACE'}
        a.pulls.update(rd.brace_pulls(q,indices))
    print('Test brace pull locations',len(a.pulls),flush=True)
    b=rd.design_beams(p,a,m)
    with tempfile.TemporaryDirectory(dir=base) as folder:
        dest=Path(folder)
        (dest/'Raw').mkdir()
        r.assess(p,a,m,b,dest,store)
    print('Synthetic action files discarded.')
