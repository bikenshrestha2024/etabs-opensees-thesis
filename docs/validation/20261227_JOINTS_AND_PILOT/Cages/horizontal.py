"""Alternative jamb row assignment, kept separate from the archived wall steel."""
from diagonal_fit import area,read,write,need

def main():
    original=15*area(20)
    interrupted=23*area(20)/2
    z=[75+50*j for j in range(28)]
    low=[0,2,5,7,10,12]
    primary=sorted(low+[27-j for j in low])
    main_z=[z[j] for j in primary]
    upper=[z[j] for j in range(14) if j not in primary]
    lower=sorted(1500-v for v in upper)
    pitch=max(b-a for a,b in zip(main_z,main_z[1:]))
    need(len(upper)==len(lower)==8 and sorted(main_z+upper+lower)==z,'double credit')
    need(len(main_z)*area(25)>=original and len(upper)*area(25)>=interrupted and area(25)/pitch>=area(20)/100,'steel')
    need(min(b-a-25 for a,b in zip(z,z[1:]))>=25 and min(z)-12.5>=40,'spacing')
    rows=[]
    for b in read('Diagonal_trial'):
        k=int(b['floor'])
        v=float(b['clear_each'])
        need(v-5>=25 and v-5+float(b['links_mm'])>=float(b['bar_mm']),'side gap')
        wall,_,opening=b['beam'].split('_')
        left,right=[float(x)*1000 for x in opening[3:].split('-')]
        at=lambda ids:' '.join(str(3800*k-dz) for dz in ids)
        rows.append(dict(beam=b['beam'],floor=k,each_face_horizontal_diameter=25,outer_y_from_wall_face=40,
            main_z=at(main_z),extra_z_above_current_opening=at(lower),extra_z_below_next_opening=at(upper) if k<25 else 'roof reserve only',
            trim_x_start=left-900,trim_x_end=right+900,main_max_pitch=pitch,main_area_15D20=original,
            main_trial_12D25=12*area(25),extra_per_edge_target=interrupted,extra_each_8D25=8*area(25),
            clear_horizontal=25,clear_plate_to_cage=v,clear_curtain_to_cage=v-5,
            trial_inside_face=float(b['curtain_face'])+5,
            release='HOLD. Row capacity only. Verify hooks, main continuations, sill, confinement and new effective depths.'))
    need(len(rows)==100,'count')
    write('Horizontal_trial',rows)
    print('Headers',len(rows),'clear to cage',min(q['clear_curtain_to_cage'] for q in rows),'main pitch',pitch,'clear horizontal',25)

if __name__=='__main__':
    main()
