"""Keep local 2 m section tests with the connected-line classification. [REF Plate/README.md]"""
from wall import here,save,read,register,need,sqrt,defaultdict
def run():
    data=[]
    headers=defaultdict(set)
    for h in read(here/'Headers.csv'):
        name=h['beam'].split('_')
        headers[h['layout'],name[0],int(h['floor'])].add(name[-1])
    reg=register()
    for row in read(here.parent/'Build/PierSizing.csv'):
        need(reg[row['layout']]==row['model_sha256'],'pier')
        if float(row['length_mm'])!=2000:continue
        need(float(row['thickness_mm'])==600 and float(row['net_mm'])==564,'net')
        line,band,span=row['pier'].split('_')
        k=round(float(row['z_m'])/3.8)+1
        need(headers[row['layout'],line,k]=={'gap8-10','gap14-16'},'both openings')
        v=float(row['V_kN'])
        limit=.62*sqrt(45)
        data.append(dict(layout=row['layout'],model_sha256=row['model_sha256'],pier=row['pier'],floor=k,
             openings=2,continuous_width_mm=8000,overall_width_mm=12000,local_width_mm=2000,clear_height_mm=2300,
             line_lw_t=20,local_lw_t=2000/600,local_h_lw=1.15,local_geometry_short_mm=400,
             cut_shear_case=row['shear_case'],cut_kN=v,local_net_stress_MPa=v*1e3/(.8*2000*564),
             local_net_all_shear_index=v*1e3/(.8*2000*564*limit),local_RC_sizing_shear_index=row['shear_use'],
             trial_t500_net_index_at_same_V=v*1e3/(.8*2000*464*limit),trial_t500_half_leaf_mm=232,
             trial_t500_CWT_depth_short_mm=40+236-232,
             geometry='REVIEW_SEGMENT_CLASSIFICATION'))
    need(len(data)==700,'segments')
    save('ShortSegments',data)
    print('Short segments',len(data),max(r['local_net_all_shear_index']for r in data),
        sum(r['local_net_all_shear_index']>1 for r in data),sum(r['trial_t500_net_index_at_same_V']>1 for r in data))
if __name__=='__main__':run()
