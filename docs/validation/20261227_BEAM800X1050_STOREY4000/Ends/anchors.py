"""Anchorage alternatives. No dimensions here change the analysis or its weight.
Required forces are thresholds, not assigned resistance of an existing detail.
"""
from bearing import *
def scenarios():
    out=[]
    for row in read(ROOT/'Bearing.csv'):
        if row['case']!='guided':continue
        vd=float(row['local_MPa'])*A/1000.
        for width,rows,projection,root in product((900.,1100.),(16,24),(20.,30.),(40.,50.)):
            # 100 mm nominal row pitch. Require every key clear of each rebar
            # plane, only possible with an outward addition rather than a cut.
            # Top and bottom system dimensions are fixed. Residual steel wall
            # is reduced in this concept. No confinement is claimed.
            n=4*rows
            press=vd*1000/(width*projection*n)
            tau=vd*1000/(width*root*n)
            area=4*1.30*LEN
            out.append(dict(layout=row['layout'],column=row['column'],floor=row['floor'],foot=row['foot'],
                required_kN=vd,key_count_per_face=rows,effective_width_mm=width,projection_mm=projection,
                concrete_root_height_mm=root,ave_bearing_MPa=press,gross_bearing30=press/REF,
                root_shear_demand_MPa=tau,max_to_mean_at_30=REF/press,
                at_half_keys_bearing30=2*press/REF,cover_remaining_if_cut_mm=40.-projection,
                jacket_residual_lower_mm=70.-projection,
                jacket_residual_upper_mm=150.-projection,interface_MPa=vd/area/1000,
                closed=False,status='Do not cut cover. New outer collar geometry, breakout and stiffness need verification.'))
    save('CollarOptions',out)
    for n in (16,24):
        z=[r for r in out if r['key_count_per_face']==n and r['effective_width_mm']==1100 and r['projection_mm']==30 and r['concrete_root_height_mm']==50]
        print(n,len(z),[(k,max(r[k]for r in z))for k in ('required_kN','gross_bearing30','root_shear_demand_MPa','at_half_keys_bearing30')])
if __name__=='__main__':scenarios()
