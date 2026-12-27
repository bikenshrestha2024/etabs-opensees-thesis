"""Summarize completed common-frame rechecks. Inputs stay in the width-study archive."""
import csv, hashlib, math
from pathlib import Path

here = Path(__file__).resolve().parent
pin = '113d9ae48bfdd3cbe36b1d976fac5c8af9f9743e78045c2f53dda185eed2d3be'

def save(name, rows):
    with (here/name).open('w', encoding='utf8', newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def table(folder, name):
    with (folder/(name+'.csv')).open(encoding='utf8', newline='') as stream:
        return list(csv.DictReader(stream))


def bound(row):
    # For symmetric steel, uniform tensile yield gives zero moment.
    # Releasing tensile force and adding compression must both increase N.
    # The arm of either change about the section centre cannot exceed D/2.
    assert row['case'].startswith('M5 ESM_ULS_STABILITY_Y') and int(row['storey'])==12
    strength=0.87*550
    max_tension=0.04*1300**2*strength/1000
    tension=-float(row['N_kN'])
    my,mz=(abs(float(row[k])) for k in ('My_kNm','Mz_kNm'))
    assert 0<tension<max_tension
    upper=(max_tension-tension)*.650
    return dict(column=row['column'],storey=row['storey'],case=row['case'],tension_kN=tension,
                abs_My_kNm=my,abs_Mz_kNm=mz,steel_limit_mm2=67600,steel_stress_MPa=strength,
                pure_tension_bound_kN=max_tension,uniaxial_moment_bound_kNm=upper,
                demand_over_uniaxial_bound=max(my,mz)/upper,
                demand_over_project_linear_interaction_bound=(my+mz)/upper,
                actual_cage_interaction=float(row['bending_use']),status='HOLD')


def summary():
    if not __debug__:raise RuntimeError('Run with assertions enabled')
    evidence=[]
    holds=[]
    for file in sorted(here.glob('Mesh*/Result.csv')):
        folder=file.parent
        mesh,adjacency,route=folder.name[4:].split('_')
        moment,shear={'105':(1.05,1.05),'100':(1.,1.),'native':(1.005,1.02)}[mesh]
        assert hashlib.sha256((folder/'Sources.csv').read_bytes().replace(b'\r\n',b'\n')).hexdigest()==pin
        refs=table(folder,'Sources')
        assert [r['layout']for r in refs]==['M0','M1','M3','M5']
        assert all(int(r['folders'])==49 and int(r['groups'])==41 for r in refs)
        result,=table(folder,'Result')
        beams,columns,joints=(table(folder,name)for name in ('Beams','Columns','Joints'))
        assert len(beams)==1786 and len({r['beam']for r in beams})==750
        assert len(columns)==450 and len(joints)==900
        assert float(result['max_steel_ratio'])<=.04 and int(result['wall_terminal_faces_on_hold'])==500
        assert sum(r['strong_column']=='WAIVED_AT_ROOF'for r in joints)==36
        assert all(float(r['width_mm'])==800 and float(r['depth_mm'])==1000 for r in beams)
        assert all(float(r['size_mm'])==1300 for r in columns)
        raised={float(r['brace_factor']) for r in columns if float(r['brace_factor'])>1}
        assert raised=={'plain':set(),'yield':{2.276582618006336,2.75},'275':{2.75}}[adjacency]
        for r in beams:
            v=shear*max(float(r[k])for k in ('analysis_kN','capacity_kN','pull_kN'))
            both=max(v,shear*float(r['max_pull_kN']))
            d=min(float(r[k+'_d_mm'])for k in ('top','bottom'))
            for value,key in ((v,'tau_MPa'),(both,'max_pull_tau_MPa')):
                assert math.isclose((value+2*float(r['T_kNm']))/.8/d,float(r[key]),abs_tol=1e-7)
        flagged=lambda r:bool(r['reason']) or float(r['use'])>1
        assert sum(map(flagged,beams))==int(result['Bflags'])
        assert sum(map(flagged,columns))==int(result['Cflags'])
        if adjacency=='275':
            checks=[bound(r)for r in columns if flagged(r)]
            assert len(checks)==6 and sum(r['demand_over_uniaxial_bound']>1 for r in checks)==4
            assert all(r['demand_over_project_linear_interaction_bound']>1 for r in checks)
            if not holds:holds=checks
            assert holds==checks
        for r in beams:
            if flagged(r) or float(r['max_pull_use'])>1 or r['max_pull_reason']:
                evidence.append((folder.name,r))
        if folder.name=='Mesh105_275_offset':
            save('Sources.csv',refs)
        yield dict(variant=folder.name,beam_moment_factor=moment,beam_shear_factor=shear,
                   brace_adjacent_factors=' '.join(str(x)for x in sorted(raised)) or '1.0',
                   beam_flags=result['Bflags'],column_flags=result['Cflags'],joint_flags=result['Jflags'],
                   max_beam_use=result['maxB'],max_column_use=result['maxC'],peak_beam_stress_MPa=result['peak_tau'],
                   larger_pull_flags=result['max_pull_flags'],larger_pull_stress_MPa=result['max_pull_peak_MPa'],
                   beam_zone_faces_second_layer=result['double_faces'],max_column_steel_ratio=result['max_steel_ratio'],
                   projected_column_lane_misses=result['below_25'],projected_column_crossing_misses=result['cross_under25'],
                   projected_wall_crossing_misses=result['wall_under25'],wall_end_faces_held=500,status='HOLD')
    save('ColumnBounds.csv',holds)
    save('BeamExceptions.csv',[dict(variant=k,**r) for k,r in evidence])


if __name__=='__main__':
    rows=list(summary())
    assert len(rows)==12
    save('Factors.csv',rows)
    for r in rows: print(r['variant'],r['beam_flags'],r['column_flags'],r['larger_pull_flags'])
