"""Whole-building review. Signed CQC contributions to a common cut are not peaks of individual groups."""
from verify import root,base,read,near,peak
import math,csv
from collections import Counter
def local(key):
    with (root/(key+'.csv')).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def write(k,rows):
    with (root/(k+'.csv')).open('w',encoding='utf8',newline='') as f:
        c=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        c.writeheader()
        c.writerows(rows)
def run():
    summaries,stories=[],[]
    sets={k:local(k) for k in ('FrameByFloor','FrameByLayout','Reserve95TransferByLayout','Reserve95TransferByFloor','StoreySharing','CoreFamilies','DirectFrame')}
    for w in (800,750):
        tables={k:read(w,k) for k in ['Build/'+s for s in ('Weights','Periods','Spectrum','Paths','PierSizing','Braces','Panels')]+['Plate/Headers','Plate/Contact','Plate/Exchange']}
        rc=local(f'RC/U{w}/Result')[0]
        assert len(local(f'RC/U{w}/Beams'))==1786 and len(local(f'RC/U{w}/Columns'))==450
        for m,n in [('M0',0),('M1',20),('M3',56),('M5',112)]:
            picks={k:[r for r in v if r['layout']==m and int(r.get('width_mm',w))==w]for k,v in (sets|tables).items()}
            def t(k):return picks['Build/'+k]
            g,=t('Weights')
            h=g['model_sha256']
            for rows in picks.values():
                assert all(r.get('model_sha256',h)==h for r in rows)
            assert len(t('Braces'))==n and len(t('PierSizing'))==225 and len(t('Panels'))==350
            near(sum(float(r['supports_kN'])for r in t('Paths')),g['full_D_L_kN'])
            gravity=sum(float(r['base_columns_percent'])*float(r['supports_kN'])for r in t('Paths'))/float(g['full_D_L_kN'])
            periods=[r for r in t('Periods')if r['state']=='ULS']
            spec=[r for r in t('Spectrum')if r['state']=='ULS']
            fam={r['family']:r for r in picks['CoreFamilies']}
            for i in range(26):
                def sub(seq,loc):return [r for r in seq if not i or loc(r)==i]
                def floor(r):return int(r['storey'])
                def z(r):return round(float(r['z_m'])/3.8)
                a,=sub(picks['FrameByFloor' if i else 'FrameByLayout'],floor)
                tr,=sub(picks['Reserve95TransferByFloor' if i else 'Reserve95TransferByLayout'],floor)
                pi=sub(t('PierSizing'),lambda r:z(r)+1)
                br=sub(t('Braces'),lambda r:z(r)+1)
                sl=sub(t('Panels'),z)
                cb=sub(picks['Plate/Headers'],lambda r:int(r['floor']))
                assert len(pi)==(9 if i else 225) and len(sl)==(14 if i else 350) and len(cb)==(4 if i else 100)
                ids={r['pier'] for r in pi}
                row=dict(width_mm=w,layout=m,storey=i or 'ALL',CHS=len(br),active_FVD=0,
                   shared_amplified_beam_flags=a['beam_over'],shared_amplified_column_flags=a['column_over'],
                   M0_95_beam_flags=tr['beam_over'],M0_95_column_flags=tr['column_over'],
                   pier=peak(pi,'use'),pier_inplane=peak(pi,'bending_use'),pier_out=peak(pi,'out_of_plane_use'),
                   pier_shear=peak(pi,'shear_use'),IS_separate=peak(pi,'is_shear_use'),P36=peak(pi,'plate_use'),
                   stud=peak([r for r in picks['Plate/Exchange']if r['pier']in ids],'shear_use'),
                   contact_50pct=peak([r for r in picks['Plate/Contact']if r['pier']in ids],'effective_50pct_use'),
                   slab=peak(sl,'use'),coupling_bound=peak(cb,'use'),brace_pin=peak(br,'workpoint_use')if br else '',
                   model_sha256=h)
                for axis in 'XY':
                    sh,=[r for r in picks['StoreySharing']if r['state']=='ULS'and r['case']==axis+'_E0'and floor(r)==(i or 1)]
                    for key in ('shear_kN','column_pct','wall_path_pct','brace_pct','OT_kNm','column_OT_pct','wall_path_OT_pct','brace_OT_pct'):
                        row[axis+'_'+key]=sh[key]
                    for suffix in ('_pct','_OT_pct'):
                        near(sum(float(sh[k+suffix]) for k in ('column','wall_path','brace')),100.)
                    if not i:
                        p,=[r for r in periods if r['axis']==axis]
                        for key in ('used_s','ESM_kN','mass_pct','drift_pct'):
                            row[axis+'_'+key]=p[key]
                if i:
                    stories.append(row)
                    continue
                near(row['coupling_bound'],fam['RETAINED']['diagonal_use'])
                row.update(full_D_L_kN=g['full_D_L_kN'],active_kN=g['active_Table5_kN'],gravity_col_pct=gravity,
                    drift_MRSM_pct=peak(spec,'peak_drift_pct'),CB_static=fam['ESM_ULS']['diagonal_use'],
                    CB_spectrum=fam['MRSM_ULS']['diagonal_use'],common_RC_flags=rc['Bflags'],common_RC_max_pull_flags=rc['max_pull_flags'])
                for v in picks['DirectFrame']:
                    for key in ('direct_MPa','direct_flexure','direct_column','capacity_MPa_over','annex_b_column_over'):
                        row[v['family']+'_'+key]=v[key]
                summaries.append(row)
    assert len(stories)==200 and len(summaries)==8
    write('System',summaries)
    write('Floors',stories)
    print('Checked all 200 storey rows and 8 layouts at two widths')
if __name__=='__main__':run()
