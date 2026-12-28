"""No-credit opening reinforcement trial with the existing 235303 web and end steel as independent reservations."""
from diagonal_fit import read,write,need,area

def main():
    rows=[]
    for w in read('Pier_masks'):
        line,_,extent=w['pier'].split('_')
        if not line.startswith('X'):
            continue
        x1,x2=map(int,extent[1:].split('-'))
        center=x1==10
        zone=int(w['zone'])
        need(zone==(800 if center else 400),'end zone')
        for edge,sign in (([(x1,1),(x2,-1)] if center else [(x2,-1)] if x1==6 else [(x1,1)])):
            # Positions from jamb inward. Add a line between each pair of web rows.
            if center:
                original=[zone+30+90*j for j in range(10)]
                extra=[x+45 for x in original]
            else:
                original=[zone+50+100*j for j in range(12)]
                extra=[x+50 for x in original[:10]]
            # 4 m pier also retains the web on both sides of Y12, beyond this 900 mm trial strip.
            placed=sorted(original+extra)
            clear=min(y-x-20 for x,y in zip(placed,placed[1:]))
            need(clear>=25 and (not center or extra[-1]+10<=1700),'strip')
            last_allowed=placed[0]-25-10-float(w['db'])/2
            need(last_allowed>0 and max(placed)<(x2-x1)*1000-zone,'wall')
            local=lambda a:' '.join(map(str,a))
            wallx=lambda a:local([edge*1000+sign*z for z in a])
            rows.append(dict(jamb_x_mm=edge*1000,pier=w['pier'],floor=w['floor'],end_zone=zone,end_pct_unchanged=w['boundary_pct'],
                required_additional_per_face=10*area(20),offered_additional_per_face=len(extra)*area(20),
                last_end_bar_centre_from_jamb_max=last_allowed,trial_main_x_per_face=wallx(original),extra_x_per_face=wallx(extra),
                extra_vertical_length_floor_mm=3800,interleaved_clear=clear,opposite_web_transition_min=placed[-1]+45,
                horizontal_extra_target_per_face=11.5*area(20),horizontal_extra_provided_per_face=12*area(20),
                horizontal_extension_each_end=720,horizontal_length=3440,release='HOLD. Coordinate horizontal trim and end confinement, sill, orthogonal intersection and full height.'))
    need(len(rows)==200,'coverage')
    write('Trim_strips',rows)
    print('Jamb strips',len(rows),'minimum clear',min(r['interleaved_clear'] for r in rows),'maximum zone percentage',max(float(r['end_pct_unchanged']) for r in rows))

if __name__=='__main__':
    main()
