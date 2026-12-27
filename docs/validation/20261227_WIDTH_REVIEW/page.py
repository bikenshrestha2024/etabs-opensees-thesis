"""Build the comparison from verified project results."""
from verify import *
from html import escape
pub='../../../REPORTS/STUDIES/P36_WIDTH/ALL_LAYOUTS/UNIFORM/20261227_WIDTH_REVIEW/'

def summary(w):
    def rows(key):return read(w,key)
    f,=rows('Frame/Result')
    beams=rows('Frame/Beams')
    columns=rows('Frame/Columns')
    slab=rows('Build/Panels')
    pier=rows('Build/PierSizing')
    brace=rows('Build/Braces')
    wall=rows('Plate/Summary')
    ends={r['check']:r for r in rows('Ends/Checks')}
    route=rows('Plate/Routes')
    jamb=rows('Plate/Jambs')
    flags=[a for a in beams if a['reason']]
    worst=max(beams,key=lambda a:float(a['use']))
    def out(items,key):return f"{sum(float(a[key])>1 for a in items):,} / {len(items):,}  ·  {peak(items,key):.4f}"
    def end(key):
        a=ends[key]
        return f"{a['exceed']} / {a['count']}  ·  {float(a['peak']):.4f}"
    def plate(key):
        a,=[a for a in wall if a['table']==key and a['group']=='all']
        return f"{a['above']} / {a['scope']}  ·  {float(a['peak']):.4f}"
    def depth(c):
        t=rows('Frame/Depth_BOTH_MAX_C'+str(c))[-1]
        return ('>' if int(t['missing_spans']) else '')+t['depth_mm']
    table=[
        ('Beam zones, support reactions',out(beams,'use'),'Frame/Beams'),
        ('Beam zones, larger reaction both ends',out(beams,'max_pull_use'),'Frame/Beams'),
        ('Beam flexure',out(beams,'flexure'),'Frame/Beams'),
        ('Columns, combined checks',out(columns,'use'),'Frame/Columns'),
        ('Joints, flagged directions',f['Jflags']+' / 900','Frame/Joints'),
        ('Plate wall piers, section sizing',out(pier,'use'),'Build/PierSizing'),
        ('Coupling beams, diagonal steel',plate('Headers'),'Plate/Headers'),
        ('Slab panels',out(slab,'use'),'Build/Panels'),
        ('CHS, design length',out(brace,'use'),'Build/Braces'),
        ('CHS, workpoint length',out(brace,'workpoint_use'),'Build/Braces'),
        ('Receiver, gravity on net section at 30 MPa',end('gravity_net_30'),'Ends/ColumnContact'),
        ('Receiver, all six components on wall',end('all_six_full'),'Ends/WallContact'),
        ('P36, full cut to studs',plate('Exchange'),'Plate/Exchange'),
        ('P36, 50% projected contact',plate('Contact'),'Plate/Contact'),
        ('Local short segments, classification open','700 / 1,575','Plate/ShortSegments'),
        ('Confined jambs with sampled detail',f"{len(jamb)} / {sum(a['confined']=='True' for a in route)}",'Plate/Routes'),
    ]
    S=rows('Build/Spectrum')
    weights=rows('Build/Weights')
    return dict(width=w, f=f, table=table, beams=beams, flags=flags, floor=Counter(a['storey'] for a in flags),
        affected=len({a['beam'] for a in flags}),worst=worst, weights=weights,periods=rows('Build/Periods'),
        drift=peak(S,'peak_drift_pct'),balance=peak(S,'corrected_CQC_pct'),gravity=max(abs(float(a['residual_kN'])) for a in weights),
        d13=depth(1300),d135=depth(1350),columns=columns,
        alt=out(rows('Frame/ColumnSensitivity'),'trial_biaxial'),
        larger=[out([a for a in rows('Frame/ColumnSizing') if float(a['size_mm'])==v],'use') for v in (1350,1400)])

def both():
    return [summary(w) for w in widths]

def spectrum(pair,state):
    for i,name in enumerate(names):
        record=[name]
        for data in pair:
            x,y=sorted([a for a in data['periods'] if a['layout']==name and a['state']==state],key=lambda r:r['axis'])
            record += [f"{float(data['weights'][i]['active_Table5_kN']):,.0f}", f"{float(x['used_s']):.3f}",
                       f"{float(y['used_s']):.3f}",f"{float(x['ESM_kN']):,.0f}", f"{float(y['ESM_kN']):,.0f}"]
        yield record

def page():
    a,b=pair=both()
    def table(labels,rows,tid=''):
        header=''.join('<th>'+v+'</th>' for v in labels)
        body=''.join('<tr>'+''.join('<td>'+str(v)+'</td>' for v in row)+'</tr>' for row in rows)
        return '<div class="scroll"><table><thead><tr>'+header+'</tr></thead><tbody id="'+tid+'">'+body+'</tbody></table></div>'
    def link(href,t):return f'<a href="{href}">{t}</a>'
    def grid():
        for x,y in zip(a['table'],b['table'],strict=True):
            assert x[0]==y[0]
            yield [x[0],link('Level750/'+x[2]+'.csv',x[1]),link('Level800/'+y[2]+'.csv',y[1])]
    head=['Layout']+ [v+' · '+n for v in ('750','800')for n in ('W kN','Tx s','Ty s','Vx kN','Vy kN')]
    p="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Beam width comparison | M0–M6</title><style>
:root{font:16px/1.5 'Segoe UI',system-ui,sans-serif;color:#142e43;background:#f1f5f6}
body{max-width:1180px;margin:auto;padding:30px 4% 64px}h1,h2,p{margin:0 0 .55rem}
h1{font:600 clamp(28px,4vw,43px)/1.2 Georgia,serif;letter-spacing:-.02em}h2{font-size:21px}header,section{padding:22px 26px;border-radius:12px;margin-bottom:18px}
header{background:#10364b;color:#fff}small{display:block;color:#ade0db;font-weight:600;margin-bottom:12px;letter-spacing:.09em}section{background:white;border:1px solid #d9e4ea}
a{color:#006774;text-underline-offset:3px}nav{display:flex;flex-wrap:wrap;gap:12px 22px;font-weight:600;margin:12px 0 21px}
strong{color:#8c351c}table{border-collapse:collapse;font-size:14px;min-width:100%;font-variant-numeric:tabular-nums}
td,th{padding:8px 12px;text-align:right;border-bottom:1px solid #e5ecef;white-space:nowrap}
td:first-child,th:first-child{text-align:left}th{background:#e5eff3}td:nth-child(2){font-weight:600}tr:hover{background:#f3f8fa}
.scroll{overflow:auto;margin:10px 0 15px}select{font:inherit;border:1px solid #b8c8d1;background:white;border-radius:6px;padding:5px}
.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}.cols section{border-top:4px solid #188078}
.note{background:#fff5e8;padding:10px 16px;border-left:4px solid #c7772d;margin:12px 0}
</style><header><small>27 DEC 2026 &nbsp; / &nbsp; DIRECT OPENSEES &nbsp; / &nbsp; M0–M6</small>
<h1>From the baseline to the braced layouts</h1><p>1,000 mm depth · 1,300 mm square columns · M45 · Fe550 · P36 · fixed openings</p></header>"""
    p+='<nav>'+''.join(link(pub+name+'.'+ext,label) for name,ext,label in [('WidthReview','pdf','Read report'),('WidthReview','docx','Word'),('Level750','xlsx','750 workbook'),('Level800','xlsx','800 workbook')])+link('README.md','Methods and sources')+'</nav>'
    import first
    p+=first.html(table,link,pub)
    p+='<div class="cols">'
    for s in pair:
        w=s['width']; k=s['worst']; f=s['f']
        p+=f"""<section><h2>{w} × 1,000 mm · {'comparison' if w==750 else 'reference'}</h2>
        <p><strong>{len(s['flags'])} beam zones on {s['affected']} spans and {f['Cflags']} columns flagged</strong></p>
        <p>Beam {k['beam']} · floor {k['storey']} · {k['zone'].lower()}<br>Peak equivalent shear stress {float(f['peak_tau']):.3f} MPa against 4.000 MPa.</p>
        <p>Column {f['critical_column']} · peak ratio {float(f['maxC']):.4f}<br>{escape(f['critical_case'])}</p>
        <a href="Level{w}/Frame/Result.csv">Frame results</a> &nbsp; <a href="Level{w}/Views/U{w}/README.md">Model exports</a></section>"""
    p+='</div><section><h2>Decision</h2><p class="note"><strong>Both widths remain on hold.</strong> Keep U800 as the comparison reference. Neither schedule releases the eight peak checks or the Northridge history.</p>'
    p+='<p>The 50 mm reduction saves 4,608 kN of dead load per building. It also removes 6.25% of the beam width. Each model was rebuilt and solved, including the corrected height of the steel receivers and the net stud weight. Beam stress includes torsion and capacity shear.</p>'
    p+='<h2>Demand and capacity</h2><p>Each result links to the underlying member rows. The first numbers count exceedances and checks. The last is the maximum demand divided by capacity. A geometric count or sampled detail is labelled separately.</p>'
    p+=table(['Check','750 mm','800 mm'],grid(),'checks')
    p+='<p>Each frame row uses the common envelope across seven layouts. The larger-reaction branch is an alternative on the same beam zones. Do not add the two counts. Contact models and full cut transfer are sensitivities. A numerical screen cannot qualify a connection.</p></section>'
    p+='<section><h2>Where the checks diverge</h2><p>Floor 12 has 20 beam zones above the capacity shear limit at both widths. The narrower section adds 44 zones on floor 13 and 20 at the roof. On floor 13, beam 403 needs 1,000.22 mm of effective depth against the 943 mm provided. This includes the 1.05 factor and an independent torque envelope.</p>'
    p+='<p>The ten column flags come from the M5 and M6 static Y stability comparisons, with the 2.75 adjacent-member factor. In the separate MRSM check the peak interaction ratios are 0.7570 and 0.7670 for 750 and 800 mm. The static flags remain visible as sensitivities.</p></section>'
    p+='<section><h2>Layout response</h2><label>Limit state &nbsp; <select id="state"><option>ULS</option><option>SLS</option></select></label>'
    for state in ('ULS','SLS'):
        p+=f'<div data-view="{state}">'+table(head,spectrum(pair,state),state.lower())+'</div>'
    p+='<p>W is active seismic weight. T is the smaller of the Rayleigh period and 1.25 times the empirical period for that direction. V is comparative static base shear. This 95 m building is ineligible for ESM alone at ULS. The static method is permitted at SLS. The response spectrum check uses 40 modes.</p>'
    for w in widths:
        p+=f'<p>{w} mm &nbsp; '+ ' &nbsp; · &nbsp; '.join(link(f'Level{w}/Build/{key}.csv',name) for key,name in [('Weights','Weight'),('Components','Self weight'),('Assignments','Floors'),('Paths','Paths'),('AppliedFactors','Factors'),('Periods','Periods and drift'),('Spectrum','MRSM'),('Jobs','Stages')])+'</p>'
    p+='</section><section><h2>What would need to change?</h2>'
    p+='<p>These depths are the first 25 mm steps with a complete beam schedule under frozen actions and the larger support reaction. A change of section needs new weights, periods, forces and detailing.</p>'
    p+=table(['Column size','750 width, depth in mm','800 width, depth in mm'],[[str(c)+' mm']+[link(f"Level{s['width']}/Frame/Depth_BOTH_MAX_C{c}.csv",escape(s[key])) for s in pair] for c,key in [(1300,'d13'),(1350,'d135')]],'depth')
    p+='<p>Review axial force with concurrent biaxial moments, anchorage, contact and wall boundary transfer before adopting an alternative. The models include hardware mass. They omit connection compliance and active device response.</p>'
    p+='<nav>'+link('BeamDrivers.csv','Beam force sources')+link('ColumnSummary.csv','Column cases')+link('Level750/Plate/Comparison.csv','P36 and opening checks')+link('Hardware/FloorHeight.csv','Receiver elevations')+'</nav></section>'
    p+='<script>const state=document.querySelector("#state");state.onchange=()=>document.querySelectorAll("[data-view]").forEach(v=>v.hidden=v.dataset.view!==state.value);state.onchange()</script></html>'
    (root/'index.html').write_text(p,encoding='utf8',newline='\n')

if __name__=='__main__':page()
