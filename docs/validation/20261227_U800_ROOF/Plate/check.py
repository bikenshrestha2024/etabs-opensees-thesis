"""U800 Fe550 evidence guards and hand checks. [REF Plate/README.md]"""
from wall import detail, register, here, read, source_rows
from math import isclose, pi, sin,cos,radians
def checks():
    # A pair of inclined groups equilibrates both signed force components.
    for level in range(1,26):
        r=detail(level)
        assert r['fy_MPa']==550
        t=radians(r['angle_deg'])
        assert isclose(r['As_mm2'],r['bars_per_diagonal']*pi*r['db_mm']**2/4)
        assert r['face_cover_mm']>=40 and (level<25 or r['roof_tip_cover_mm']>=40)
        assert r['link_index']<=1 and r['hook_gap_mm']>=0 and r['seat_use']<=1
        assert isclose(r['seat_projection_mm'],60*r['db_mm']*cos(t)+r['db_mm']*sin(t)/2)
    assert len(register())==7
    if (here/'Sources.csv').is_file():
        files=read(here/'Sources.csv')
        assert len(files)==343 and len({(r['layout'],r['case']) for r in files})==343
        for name,model in register().items():
            assert [r for r in files if r['layout']==name]==source_rows(name,model)[1]
        rows=read(here/'Headers.csv')
        assert len(rows)==700 and len({(r['layout'],r['beam'])for r in rows})==700
        for r in rows:
            a=radians(float(r['angle_deg']))
            req=(float(r['V_or_2M_kN'])/sin(a)+float(r['N_kN'])/cos(a))/.957
            assert isclose(req/float(r['As_mm2']),float(r['use']),rel_tol=1e-9)
        assert len(read(here/'CommonBoundaries.csv'))==225
    print('Geometry, source and available action checks completed')
if __name__=='__main__': checks()
