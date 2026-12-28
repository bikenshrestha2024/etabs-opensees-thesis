"""Estimate replacement reinforcement from adjacent Fe550 grids. [REF Plate/README.md]"""
from wall import here,detail,read,save,register,need,json,area,ceil,defaultdict

def run():
    groups=defaultdict(list)
    reg=register()
    for r in read(here.parent/'Build/PierSizing.csv'):
        need(r['model_sha256']==reg[r['layout']]and float(r['rebar_MPa'])==550,'source')
        if r['pier'].startswith('X'):
            groups[r['pier']].append(r)
    need(len(groups)==150 and all(len(g)==7 for g in groups.values()),'X coverage')
    seats=[]
    for line in ('X6','X12'):
        for floor in range(1,26):
            d=detail(floor)
            for a in (8,14):
                name=f'{line}_Z{3.8*floor-1.5:g}_gap{a}-{a+2}'
                spans=['6-8','10-14'] if a==8 else ['10-14','16-18']
                keys=[f'{line}_Z{3.8*(floor-1):g}-{3.8*floor-1.5:g}_X{pair}'for pair in spans]
                raw=groups[keys[0]]+groups[keys[1]]
                out=dict(beam=name,floor=floor)
                for z,field,length in [('V','web_bars',2000),('H','horizontal_bars',2300)]:
                    def interrupted(r):
                        db,pitch=json.loads(r[field])
                        return ceil(length/pitch)*area(db)
                    worst=max(raw,key=interrupted)
                    req=interrupted(worst)
                    bars=2*ceil(req/(2*area(36)))
                    out.update({z+'_source':worst['pier'],z+'_layout':worst['layout'],z+'_db_pitch':worst[field],
                                z+'_edge_need_mm2':req,z+'_extra_D36_per_edge':bars,
                                z+'_area_use':req/(bars*area(36))})
                for key,seat in zip(keys,(a*1000,(a+2)*1000)):
                    items=groups[key]
                    def end(r):
                        n,d=json.loads(r['end_bars']or '[0,0]')
                        return n*area(d)
                    width=float(items[0]['length_mm'])
                    baseline=max(end(r)for r in items)
                    grid=max(sum(json.loads(r[bar])[0]for bar in ('web_bars','horizontal_bars'))for r in items)
                    seats.append(dict(**out,pier=key,station_mm=seat,nominal_boundary_mm=.2*width,
                        max_existing_end_mm2=baseline,V_total_nominal_pct=100*(baseline+out['V_extra_D36_per_edge']*area(36))/(.2*width*600),
                        H_embed_est_mm=1440,H_seat_est_mm=1942,H_continues_above=floor<25,
                        face_reserve_mm=d['face_reserved_mm'],curtain_mm=40+grid,
                        separate_D36_layer_short_mm=40+grid+36-d['face_reserved_mm'],status='HOLD'))
    need(len(seats)==200,'jambs')
    save('Openings',seats)
    print('Seats',len(seats),'over 4 and 6 percent',*[sum(r['V_total_nominal_pct']>i for r in seats) for i in (4,6)])
    for k in ['V_edge_need_mm2','H_edge_need_mm2','H_extra_D36_per_edge','V_extra_D36_per_edge','V_total_nominal_pct','separate_D36_layer_short_mm']:
        print(k,min(r[k] for r in seats),max(r[k] for r in seats))
if __name__=='__main__':run()
