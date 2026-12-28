"""Build the priority RC review from the seven-layout schedule and the separate upper-bound checks."""
from system import local,read,peak,near
import csv, json
def matrix():
    families=local('Offset_FamiliesStates')
    assert len(families)==42
    rows=[]
    for name in ('M0','M1','M3','M5','M2','M4','M6'):
        cases=[r for r in families if r['layout']==name]
        assert len(cases)==6
        for r in cases:
            assert int(r['beam_zones'])==1786 and int(r['columns'])==450
            assert all(int(r[k])==0 for k in ('direct_flexure_over','direct_MPa_over','direct_links_over','direct_column_over','capacity105_MPa_over','pull105_MPa_over','pull_links_over','apex_over'))
        def peak_use(k):
            row,=[r for r in cases if r['state']=='ULS' and r['family']==k]
            return f"{float(row['direct_flexure']):.3f} / {float(row['direct_column']):.3f}"
        drift=max(float(r['peak_drift_pct'])for r in read(800,'Build/Spectrum')if r['layout']==name and r['state']=='ULS')
        cb,=[r for r in local('CBSummary')if r['scenario']=='271' and r['width_mm']=='800'and r['layout']==name]
        assert int(cb['beams_over'])==0
        rows.append([name,peak_use('GRAVITY'),peak_use('ESM'),peak_use('MRSM'),f"{drift:.3f}",f"{float(cb['peak_use']):.4f}",str(int(peak(cases,'max_pull_links_over')))])
    return rows
def html(table,link,pub):
    p='<section><h2>Start with M0 · no braces or dampers</h2>'
    p+='<p>The earlier 600 × 800 mm study cleared the preliminary MRSM frame checks. An M3 pier reached 1.039. In M0 the switch to U750 raised active seismic weight by 15.26% and X base shear by 27.44% while drift fell. Several model assumptions changed together.</p>'
    p+='<nav>'+link('History.md','Earlier wall and frame checks')+link('System.md','How to read these checks')+link(pub+'System.xlsx','Rebar and actions · Excel')+'</nav>'
    p+='<h2>U800 · shared RC reinforcement at 65 mm crossing offset</h2><p>Each pair shows maximum beam flexure / column axial and biaxial interaction for direct ULS actions, rounded for display. Static ULS is a comparison. The drift column is MRSM. The coupling column checks a proposed 27.1° diagonal on levels 3–5. The final column counts zones with insufficient links under the larger brace reaction.</p>'
    p+=table(['Layout','Gravity','ESM','MRSM','Drift %','Coupling','Upper flags'],matrix(),'rc')
    p+='<p class="note"><strong>Hold nonlinear analyses.</strong> The support-specific RC frame checks clear at 800 mm. At 750 mm, 56 beam zones exceed the retained limit. Across the upper-reaction checks, tighter link spacing clears the steel-area check in 20 zones. Eight remain above 4 MPa. The steel-system comparison, receiver, P36 and anchorage checks remain open.</p>'
    p+='<nav>'+''.join(link(k,t) for k,t in [('Offset_FamiliesStates.csv','Load families'),('Offset/U800/Beams.csv','Beams'),('Offset/U800/Columns.csv','Columns'),('Offset/U800/Joints.csv','Joints'),('Offset_FamiliesFlags.csv','Upper reactions'),('Spacing.csv','Tighter pitch option'),('CBReview.md','Coupling details'),('Options/README.md','Amplification assumptions')])+'</nav></section>'
    p+='<section><h2>How the core and frame interact</h2><p>Choose a width and layout. Each storey cut shows the signed contributions to X and Y shear under centred ULS spectra. Opposing forces can produce shares outside 0–100%. These values describe load transfer. Component maxima are separate.</p><label>Layout &nbsp;<select id="study">'
    floors=local('Floors')
    opts=list(dict.fromkeys((r['layout'],r['width_mm'])for r in floors))
    for i,(m,w)in enumerate(opts):p+=f'<option value="{i}">{m} · {w} mm</option>'
    p+='</select></label>'
    for i,(m,w) in enumerate(opts):
        rows=[r for r in floors if (r['layout'],r['width_mm'])==(m,w)]
        header=['Floor','X kN','Columns %','Core %','CHS %','Y kN','Columns %','Core %','CHS %','Pier','P36','Slab','CHS use']
        values=[]
        for r in reversed(rows):
            values.append([r['storey']]+[f"{float(r[a+'_'+k]):,.1f}" for a in 'XY' for k in ('shear_kN','column_pct','wall_path_pct','brace_pct')]+[f"{float(r[k]):.4f}"if r[k]else '—'for k in ('pier','P36','slab','brace_pin')])
        p+=f'<div data-floor="{i}" '+('hidden'if i else '')+' style="max-height:410px;overflow:auto">'+table(header,values,'cut'+str(i))+'</div>'
    p+='<script>const study=document.querySelector("#study");study.onchange=()=>document.querySelectorAll("[data-floor]").forEach(t=>t.hidden=t.dataset.floor!==study.value);</script>'
    p+='<nav>'+link('System.csv','Whole building')+link('Floors.csv','200 storey cuts')+link('Junctions.csv','Coupling beam and pier')+link('BaseDesign/README.md','M0 own bars')+link('Reserve95TransferByLayout.csv','Transfer to braced layouts')+'</nav></section>'
    return p+'<section><h2>Separate comparison · amplified adjacent members</h2><p>The following tables use the original, heavier schedule with the uncapped 2.75 factor. The Studio and IFC views use this earlier schedule. Use the Excel rebar workbook above for the revised RC candidate.</p></section>'
