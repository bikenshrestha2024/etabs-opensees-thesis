"""Intersect supplied common bar schedules and sleeve transferred reactions.
Only inspect complete schedules. Any uncompleted host stays unverified.
"""
from bearing import *
from functools import lru_cache
@lru_cache(None)
def inventory(layout):
    return read(ROOT/f"HostColumn_{layout}.csv")
def run():
    candidates={row['cage']:row for row in read(ROOT/'Perforations.csv')if int(row['bore_mm'])==52}
    out=[]
    for folder in sorted((BASE/'Frame'/'Common').glob('*/ColumnConfinement.csv')):
        defs=read(folder)
        bycolumn={str(row['column']):row for row in defs}
        if len(bycolumn)!=450:
            print('No complete 450-column result yet',folder.parent.name,len(bycolumn))
            continue
        src=sha(folder)
        actual=folder.with_name('ColumnCoordinates.csv')
        if not actual.exists():
            print('Awaiting final coordinates',folder.parent.name);continue
        def coords(path,cage):
            return sorted(tuple(float(r[q])for q in ('x_mm','y_mm','diameter_mm')) for r in read(path)if r['cage']==cage)
        for name in {r['cage']for r in defs}:
            assert coords(actual,name)==coords(BASE/'Frame'/'CandidateCoordinates.csv',name)
        coord_sha=sha(actual)
        added=[]
        for w in read(ROOT/'Bearing.csv'):
            if w['case']!='guided':continue
            if w['column'] not in bycolumn:
                raise ValueError('Column object absent from schedule '+w['column'])
            cage=bycolumn[w['column']]
            if not cage['cage'] in candidates:
                raise ValueError('Unrecognized cage assignment '+repr(cage))
            check=candidates[cage['cage']]
            arm=next(r for r in read(ROOT/'Ports.csv') if r['layout']==w['layout'] and r['foot']==w['foot'])
            assert abs(float(cage['x_m'])-float(arm['x_m']))<1.e-5
            assert abs(float(cage['y_m'])-float(arm['y_m']))<1.e-5
            assert abs(float(cage['bottom_z_m'])-float(arm['z_m']))<1.e-5
            assert int(cage['storey'])==int(arm['floor'])+1
            assert int(cage['n36'])+int(cage['n40'])==int(check['bars'])
            assert float(cage['pitch_throughout_mm'])==float(check['link_pitch_mm'])
            item=dict(schedule=folder.parent.name,schedule_sha256=src,layout=w['layout'],foot=w['foot'],
                column=w['column'],storey=cage['storey'],bottom_z_m=cage['bottom_z_m'],
                cage=cage['cage'],n36=cage['n36'],n40=cage['n40'],rho=cage['rho'],
                hoop_dia_mm=cage['hoop_dia_mm'],pitch_mm=cage['pitch_throughout_mm'],
                bar_clearance_mm=check['min_radial_play_mm'],net_bearing_area_mm2=check['net_area_mm2'],
                min_intercepted_hoop_planes=int(check['link_planes_excluded_at_least']),
                status='Plan fit only. Transverse interference unresolved.')
            dw=float(check['net_area_mm2'])
            dz=float(check['net_Z_mm3'])
            local=0.;expected=0.;uls=0.
            for row in inventory(w['layout']):
                if row['foot']!=w['foot']:continue
                # Upper bound when pressure and moments are maximized at different cuts.
                host=min(float(row['axial_kN'])*1000/dw+float(row['combined_moment_kNm'])*1.e6/dz,
                         float(row['PM_host_MPa'])*max(A/dw,Z/dz))
                nom=(host+float(row['diaphragm_local_MPa'])*A/dw)/REF
                exp=(host+float(row['expected_diaph_MPa'])*A/dw)/REF
                local=max(local,nom)
                expected=max(expected,exp)
                if 'SLS' not in row['family']:uls=max(uls,exp)
            item.update(coordinates_sha256=coord_sha,added_PM30_bound=local,added_PM_exp30_ULS_bound=uls,added_PM_exp30_bound=expected)
            added.append(item)
        assert len(added)==64 and len(set((r['layout'],r['foot'])for r in added))==64
        print(folder.parent.name,Counter(x['cage']for x in added),sum(x['min_intercepted_hoop_planes']for x in added))
        print([(k,round(max(r[k]for r in added),4),sum(r[k]>1 for r in added))for k in ('added_PM30_bound','added_PM_exp30_ULS_bound','added_PM_exp30_bound')])
        out+=added
    if out:save('AssignedPerforations',out)
if __name__=='__main__':run()
