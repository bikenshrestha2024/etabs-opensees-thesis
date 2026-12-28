"""Sensitivity with identical 558 mm pin stack. Candidate geometry only."""
from itertools import product
from pathlib import Path
import csv
from ends import patch, pin_stats, T, read, elastic
from math import hypot, sqrt


def index(k, thickness):
    width = min(2*thickness+16, 109.5)
    assert 280-130.5 >= 1.33*width and 480 >= 260+2*width
    return k*T/min(.75*.45*2*thickness*width, .75*.6*.45*2*thickness*279.5,
                   .75*1.8*.345*260*thickness, .9*.345*480*thickness)


def main():
    out = []
    for eye in (76, 78, 80, 82, 84, 86, 88, 90, 92, 94, 96):
        outer, inner = 46, (500-92-3*eye)//2
        tx = (outer,eye,inner,eye,inner,eye,outer)
        assert sum(tx)+6*3+2*20 == 558
        for idx, frac in product(range(3), (.3,.4,.5,.6,.7)):
            s = patch(idx,frac,eye,inner,outer,260,.9)
            a = dict(eye_mm=eye, outer_mm=outer, inner_mm=inner, forced_eye=idx+1,
                     left_fraction=frac, bound=0.90, margin_mm=s[0],
                     lug_index=max(index(f,t) for f,t in zip(s[4],tx)))
            a["balanced_patch"] = s[0] >= 0 and a["lug_index"] <= 1
            a["pin_index"] = pin_stats(s)["stress_index"] if a["balanced_patch"] else ""
            out.append(a)
        group = out[-15:]
        print(eye, inner, sum(r['balanced_patch'] for r in group),
              min(r['margin_mm'] for r in group), max(r['lug_index'] for r in group))
    with Path(__file__).with_name('Redistribution.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,out[0],lineterminator='\n')
        w.writeheader()
        w.writerows(out)


def compare():
    results = []
    for eye in (76, 90, 92):
        inner = (408-3*eye)//2
        tx = (46,eye,inner,eye,inner,eye,46)
        for n,k,im in product((12,24),(.25,1,4),(.5,1,2)):
            r=elastic(eye,n,k,im,inner)
            r["inner_mm"]=inner
            r["max_lug_index"]=max(index(r[f"q{i}"],t) for i,t in enumerate(tx))
            results.append(r)
        print(eye, {key: max(abs(r[key]) for r in results[-18:]) for key in (
              "peak_projected_index","max_lug_index","head_moment_kNm","share_index")})
    with Path(__file__).with_name('FingerContact.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,results[0],lineterminator='\n')
        w.writeheader()
        w.writerows(results)


def wall_pair():
    # Repeat the 25 paired actions behind Collectors.csv. One bay and no wall
    # load. This is the required trial area, never a qualified grade or detail.
    results = []
    cases = [r for r in read(Path(__file__).with_name('Seats.csv'))
             if float(r['share']) == .8 and int(r['seat_width_mm']) == 380]
    assert len(cases) == 25
    for t in (140, 150, 160, 170, 180):
        area = 1100*t
        for r in cases:
            sigma = 1000*.8*float(r['H_bound'])*(1+6*710/1100)/area
            tau = 1500*.8*float(r['R_bound'])/area
            results.append(dict(thickness_mm=t, case=r['case'], share=.8, fy_trial_MPa=345,
                                peak=hypot(sigma,sqrt(3)*tau)/310.5, pair_weight_kN_m=2*area*77e-6))
        print(t, max(row["peak"] for row in results[-25:]))
    assert abs(max(row["peak"] for row in results[:25])-1.11637550082) < 1e-9
    with Path(__file__).with_name('WallPair.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,results[0],lineterminator='\n')
        w.writeheader()
        w.writerows(results)


if __name__ == "__main__":
    main()
    compare()
    wall_pair()
