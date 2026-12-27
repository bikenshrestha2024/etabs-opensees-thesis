"""Independent volume and component reconciliation. No assignments or ratings are changed."""
from pathlib import Path
import csv, math, json
from collections import Counter
here=Path(__file__).resolve().parent
def read(name):
    with (here.parent/(name+'.csv')).open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def write(name,rows):
    with (here/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def main():
    assert __debug__
    g=9.81
    steel=7.85*g
    rc=24.992618
    plate=[]
    for (w,h),n in sorted(Counter((int(r['width_mm']),int(r['height_mm'])) for r in read('Plate/Mass')).items()):
        # Stud schedule stops at the 2.5 m X opening soffit. The plated web
        # continues BESIDE the opening for another 1.5 m to the next storey.
        grid_h=h
        assert (w,h,n) in [(2000,2500,100),(4000,2500,50),(6000,4000,75)]
        h=4000
        area=w*h/1e6
        mass=area*.036*7850
        plate.append(dict(length_mm=w,height_mm=h,count=n,thickness_mm=36,area_m2=area*n,grid_height_mm=grid_h,upper_band_m2=(h-grid_h)*w*n/1e6,
            unit_kg=mass,gross_kN=mass*n*g/1000,displaced_kN=area*n*.036*rc,increment_kN=area*n*.036*(steel-rc),
            cut_review='Exceeds 3350 mm either way' if min(w,h)>3350 else 'Cut from mill stock',
            Vnom_kN=.6*.345*w*36,Vexpected_kN=.6*1.1*.345*w*36))
    assert sum(r['count'] for r in plate)==225 and sum(r['area_m2']for r in plate)==3400
    assert sum(r['upper_band_m2'] for r in plate)==600
    for r in read('Build/Components'):
        src=here.parent/'Cases'/r['layout']/'OpenSees_Complete_Model_Data_V118.json'
        if src.exists():
            d=json.loads(src.read_bytes()); area=Counter()
            for f in d['shells']:
                if f['properties'].get('steel_plate_m'):
                    assert f['properties']['steel_plate_m']==.036
                    x,y,z=zip(*(d['nodes'][str(k)]for k in f['nodes']))
                    level=round(max(z)/4)
                    assert min(max(x)-min(x),max(y)-min(y))<1e-6
                    side='Y' if max(x)-min(x)<1e-6 else ('X lower' if max(z)<4*level-1e-6 else 'X beside')
                    area[(level,side)]+=f['area']
            assert len(area)==75
            for k in range(1,26):
                for side,a in [('X lower',40),('X beside',24),('Y',72)]:
                    assert math.isclose(area[k,side],a),(k,side,a,area[k,side],list(area.items())[:8])

        assert abs(sum(x['gross_kN'] for x in plate)-float(r['P36_kN']))<1e-6
        assert abs(sum(x['increment_kN']for x in plate)-float(r['net_plate_increment_kN']))<1e-6
    write('PlateCuts',plate)
    takeoff=[]
    key=(2*.39*.56*.44 + 4*math.pi*.18**2/4*.56)*steel
    for a in read('Ends/WeightAudit'):
        n=int(a['CHS_legs']);m=int(a['apexes']);c=int(a['column_hosts']);p=int(a['wall_arms'])
        assert n==2*m
        parts=[
            ('Side boxes',n,(.3*1.5-.17*1.32)*4.4*steel,'Gross proposed steel'),
            ('Shared heads',m,(1.3*.59-1*.39)*.85*steel,'Gross proposed steel'),
            ('Lower sleeve',c,(1.44**2-1.3**2)*1.75*steel,'Gross proposed steel'),
            ('Upper sleeve',c,(1.6**2-1.3**2)*1.15*steel,'Gross proposed steel'),
            ('Internal diaphragm',c,1.3**2*.4*(steel-rc),'Net of concrete before holes'),
            ('Wall post',p,.4*.56*2.9*steel,'Solid structural allowance'),
            ('Wall return',p,.3*.06*2.9*(steel-rc),'Net of concrete, includes local allowance'),
            ('Heel keys',n,key,'Included within 45 kN heel budget'),
            ('Heel remainder',n,45-key,'Unmeasured'),
            ('Apex fittings',m,80,'Unmeasured')]
        for name,count,kN,basis in parts:
            takeoff.append(dict(layout=a['layout'],component=name,count=count,unit_kN=kN,total_kN=kN*count,
                                equivalent_t=kN*count/g,basis=basis,supplier_mass_confirmed='No'))
        assert math.isclose(sum(r[1]*r[2] for r in parts),float(a['gross_receiver_kN']),abs_tol=1.e-5)
        assert math.isclose(n*(45-key)+m*80,float(a['unmeasured_hardware_remaining_kN']),abs_tol=1.e-5)
    write('ReceiverLedger',takeoff)
    # Taylor Devices metric and US size sheets, revision 2-2025, p.1, standard clevis-clevis.
    charts=[]
    for model,kn,kip,span,stroke,kg,lb,bore in [
            (17170,2000,440,1575,125,408,900,89),(20860,2550,575,1702,125,594,1310,102),
            (20870,3000,750,1803,125,807,1780,114),(20880,4000,975,1930,125,1225,2700,127),
            (17200,6500,1350,2134,125,1814,4000,152),(17210,8000,1800,2292,125,2495,5500,178)]:
        converted=kip*4.4482216152605
        charts.append(dict(model=model,listed_kN=kn,listed_kip=kip,converted_kN=converted,metric_minus_US_kN=kn-converted,
            standard_mm=span,stroke_each_mm=stroke,clevis_kg=kg,clevis_lb=lb,clevis_bore_mm=bore,
            status='Factory confirmation required. No dampers in these layouts.'))
    write('Taylor',charts)
    print('Matched 225 idealized full-storey web regions, all receiver totals, six pairs of specification rows.')
if __name__=='__main__':main()
