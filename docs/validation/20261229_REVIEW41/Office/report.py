from pathlib import Path
import json,csv
from word_base import doc,sub,para,table
dest=Path("Release")
def read(name):
    with (dest/(name+'.csv')).open(encoding='utf-8-sig')as s:
        return list(csv.DictReader(s))
tabs={}
def sheet(n, title, note, heads, w, vals, fmt='', ht=23):
    assert all(len(row)==len(heads.split('|'))==len(w) for row in vals), n
    tabs[n] = dict(title=title, note=note, heads=heads.split('|'), width=w, rows=vals, formats=fmt, ht=ht)
a=read('Governing')[0]
w=read('BeamWindows')[0]
s=read('Motion')[0]
cuts=read('PeakLedger')
fresh=read('NewChecks')
assert len(cuts)==375 and len(fresh)==27 and w['beams_at_yield_or_above']=='641'
assert abs(float(a['plate_fraction'])-.46060403456)<1e-8
sheet("Summary","P36   /   M0 Kocaeli XY    •    43 of 133 short windows",
      "The 7.5 s window starts at 2.125 s. All 3,074 accepted states passed the recorder gate. The model has neither braces nor viscous dampers.",
      "Measure|Value|Unit|Interpretation",[29,18,17,69],[
      ["Storey drift X",100*float(s["max_story_drift_X"]),"%","Peak along X during this interval."],
      ["Storey drift Y",100*float(s["max_story_drift_Y"]),"%","Peak along Y during this interval."],
      ["Pier at storey 2",float(a['dc36']),"Screen D/C","Y12_Z4-8_X6-12 at 8.840 s. The whole-pier check applies the 1.3 factor."],
      ["Concurrent steel share",100*float(a['plate_fraction']),"%","Direct signed plate shear divided by the total at the same cut and time."],
      ["Beam 644",float(next(r['ratio']for r in fresh if r['key']=='beam_shear_torsion')),"Screen D/C","Shear with torsion is the largest of the 17 decision screens."],
      ["Beam 725",float(w['yield_ratio']),"× first yield","Storey 10, element 102389 J top. Review peak strain separately from the shear decision."],
      ["P36 interaction",1.9289027388823983,"Reference","Combined axial, bending and shear actions sampled at the base."],
      ["55 mm interaction",.9644317848963484,"Reference","Same recorded history, recalculated section reference. The changed building remains to be solved."]],
      'C:z',35)
sheet('Member checks','M0   /   Checks grouped by basis',
      "The decision screens, yield or comparison references, missing evidence and absent members are different outcomes. All results come from the P36 nonlinear history.",
      'Member|Check|Basis|Status|Ratio|Storey|Location|Record s',[20,32,17,15,13,10,30,13],
      [[r['member'],r['check'],r['role'],r['status'],float(r['ratio']) if r['ratio'] else None,r['storey'],r['object'],float(r['time_s']) if r['time_s']else None] for r in fresh],
      'F:u I:z',32)
sheet('Plate floors','M0   /   Shear screens and combined plate references by floor',
      "Each ratio has its own controlling cut. L5 uses 55 mm on storeys 1–5 and 36 mm above. L5 and U55 reuse the old P36 forces in this sheet.",
      'Storey|Pier D/C|Plate D/C|P36 N-M-V|U55 N-M-V|L5 mm|L5 N-M-V|L5 pier D/C|P36 interaction cut',
      [11,14,14,15,15,11,15,15,30],
      [[int(z['storey']),*[float(z[k])for k in ('whole36','web36','ref36','ref55')],55 if int(z['storey'])<=5 else 36,None,None,z['ref36_cut']]for z in read('KocaeliXY')],
      'C:u D:u E:u F:u H:u I:u')
sheet('Signed cuts','375 simultaneous shear peaks   /   M0 Kocaeli XY',
      "Each row uses one critical instant for that cut. Plate + RC + link should recover the total. The share cannot be applied to a different time, pier or layout.",
      'Cut|Record s|Total kN|Plate kN|RC kN|Link kN|Steel share|Balance kN|Pier D/C',
      [32,13,16,16,16,13,16,15,15],[[r['cut'],*[float(r[k]) for k in ('peak_record_s','total_kN','plate_kN','rc_kN','link_kN')],None,None,float(r['dc36'])]for r in cuts],
      'C:z D:d E:d F:d G:d H:p I:u J:u')
Path('tabs.json').write_text(json.dumps(tabs,ensure_ascii=False),encoding='utf8')
doc.core_properties.title="Depth650 | Review 41 | M0 Kocaeli XY"
doc.add_heading('M0 Kocaeli XY · wall shear and beam response',1)
para('All 17 decision screens were within their stated limits over the 7.5 s P36 window. Seven comparisons exceeded their references. One concrete bar check lacks an applicable result. M0 has no braces or dampers.','43 of 133 windows complete.')
sub('Shear at the governing pier')
para('At 8.840 s the steel plate carried 46.06% of the simultaneous shear at storey 2, Y12_Z4-8_X6-12. All 375 cuts have component forces at their own peak. Their peak times differ.')
table('Total, kN|Plate, kN|RC, kN|Link, kN|Pier D/C',[[*[f"{float(a[k]):,.2f}"for k in ('total_kN','plate_kN','rc_kN','link_kN')],f"{float(a['dc36']):.5f}"]],[1.4,1.38,1.38,1.12,1.22],(0,1,2,3,4))
para('The M0 result cannot supply the missing split for M5 Gorkha XY. Its archived 1.051821 whole-pier screen remains the only decision exceedance. Each member must use its own concurrent actions.')
sub('What changes for the 55 mm trial')
para('The largest sampled plate interaction reference across the 43 windows rose from 1.90237 to 1.92890. It now occurs at the base of X6_Z0-2.5_X6-8 in M0 Kocaeli XY. Reusing the recorded forces with 55 mm gives 0.96443. The thicker lower band remains a trial until matched analyses establish how demands redistribute.')
sub('Beam response needs a separate review')
para('Beam 644 governed the decision screens at 0.78996 for combined shear and torsion. In contrast, 641 of 750 beams reached first yield. The highest recorded bar strain was 0.03301 at beam 725 on storey 10, approximately 12.00 times the yield strain. Review deformation capacity and cyclic response before accepting the section.'.replace('In contrast, 641','A total of 641'))
para(f"The calculation covered 2.125 to 9.625 s. Peak storey drift was {float(s['max_story_drift_X']):.4%} in X and {float(s['max_story_drift_Y']):.4%} in Y. It retained 3,074 states including time zero and 376 signed samples, with no relaxed step.",'Scope.',True)
doc.save(dest/'Depth650_Review_41.docx')
