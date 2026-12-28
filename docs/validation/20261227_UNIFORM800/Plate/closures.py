"""Test a closed return outside the diagonals from the U800 wall actions."""
import json
from transfer import here,read,save,need,area
from replay import register
def main():
    reg=register(here.parent/'U800')
    rows=read(here.parent/'Build/PierSizing.csv')
    need(len(rows)==1575 and all(reg[r['layout']]==r['model_sha256']for r in rows),'U800 walls')
    b={r['pier']:r for r in read(here/'U800_CommonBoundaries.csv')}
    need(len(b)==225 and all(reg[r['layout']]==r['sha']for r in b.values()),'U800 boundaries')
    data=[]
    for r in read(here/'Jambs.csv'):
        key=r['pier']
        if b[key]['net_trigger']!='True':continue
        group=[a for a in rows if a['pier']==key]
        need(len(group)==7 and len(set(a['layout'] for a in group))==7,'layout coverage')
        def amount(a):
            n,db=json.loads(a['end_bars'] or '[0,0]')
            return n*area(db)
        ref=max(group,key=amount)
        need(amount(ref)>0,'no boundary steel available')
        n,db=json.loads(ref['end_bars'])
        t=json.loads(ref['end_hoops'])['hoop_mm']
        # Optimistic rectangular return, omits bends, hooks and longitudinal tolerances.
        free=float(r['face_strip'])-40
        two=2*t+2*db+max(25,db)
        one=2*t+db
        row=2*t+((n+1)//2)*db+((n-1)//2)*max(db,25)
        data.append(dict(pier=key,station_mm=r['station'],source=ref['layout'],bars=n,diameter=db,hoop=t,
            end_area_mm2=amount(ref),clear_depth_mm=free,two_rows_mm=two,two_short_mm=two-free,
            one_row_mm=one,one_row_length_mm=row,one_nominal_fit=one<=free and row<=float(r['zone'])-80,
            smallest_16_8_short_mm=16+32+25-free,release='HOLD'))
    need(all(r['two_short_mm']>0 for r in data),'inspect any positive cases')
    save('Closures',data)
    print(len(data),min(r['two_short_mm']for r in data),max(r['two_short_mm']for r in data),
        sum(r['one_nominal_fit']for r in data),min(r['smallest_16_8_short_mm']for r in data))
if __name__=='__main__':main()
