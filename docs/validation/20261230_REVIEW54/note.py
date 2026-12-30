"""Produce the damped layout review. [REF docs/source/docs/validation/20261230_REVIEW54/note.py.md]"""
import csv
from pathlib import Path
import sys

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def _rows(p):
    with p.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def _table(doc, widths, labels, body):
    table=doc.add_table(rows=0,cols=len(widths))
    table.autofit=False
    for c,w in zip(table.columns,widths):
        c.width=Inches(w)
    for i,r in enumerate([labels]+body):
        row=table.add_row()
        if i==0:
            row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for j,(cell,value,w) in enumerate(zip(row.cells,r,widths,strict=True)):
            cell.width=Inches(w)
            fill=OxmlElement("w:shd")
            fill.set(qn("w:fill"),"233B50" if i==0 else "E9F1F5" if i%2 else "F6F8FA")
            cell._tc.get_or_add_tcPr().append(fill)
            p=cell.paragraphs[0]
            p.paragraph_format.space_before=Pt(3)
            p.paragraph_format.space_after=Pt(3)
            p.paragraph_format.line_spacing=1
            p.alignment=0 if j==0 or (i and not value[0].isnumeric()) else 2
            run=p.add_run(value)
            run.bold=i==0
            run.font.size=Pt(10.5)
            if not i:
                run.font.color.rgb=RGBColor.from_string("FFFFFF")


def _make(root):
    doc=Document()
    normal=doc.styles["Normal"]
    normal.font.name="Cambria"
    normal.font.size=Pt(11.5)
    normal.paragraph_format.space_after=Pt(6)
    normal.paragraph_format.line_spacing=1.1
    for key,size in [("Heading 1",18),("Heading 2",14)]:
        h=doc.styles[key]
        h.font.name="Times New Roman"
        h.font.size=Pt(size)
        h.font.color.rgb=RGBColor.from_string("111111")
        h.paragraph_format.space_before=Pt(7)
        h.paragraph_format.space_after=Pt(5)
    sec=doc.sections[0]
    sec.page_width=Inches(8.5)
    sec.page_height=Inches(11)
    sec.top_margin=sec.left_margin=sec.bottom_margin=sec.right_margin=Inches(1)
    p=sec.header.paragraphs[0]
    p.add_run("DAMPED OUTRIGGER STUDY     /     M0 TO M6                                  REVIEW 54").font.size=Pt(9)
    p=sec.footer.paragraphs[0]
    p.alignment=1
    field=OxmlElement("w:fldSimple")
    field.set(qn("w:instr"),"PAGE")
    p._p.append(field)
    def para(s):
        doc.add_paragraph(s)
    def note(s):
        p=doc.add_paragraph()
        p.paragraph_format.space_before=Pt(4)
        p.add_run(s).font.size=Pt(10.5)

    def page(title):
        doc.add_page_break()
        doc.add_heading(title,1)

    def fig(name,caption):
        doc.add_picture(str(root/'art'/(name+'.png')),width=Inches(6.48))
        note(caption)

    doc.add_heading('What fits within the existing wall and grid?',1)
    para('A 1,400 mm square column can meet the project compression comparison with higher concrete strength. A steel receiver can carry the zero-residual comparison within the present beam envelope. The proposed steel coupling beam still cannot transfer its expected force into the available wall length.')
    _table(doc,[1.25,2.53,2.72],['Member','Numerical option, mm','Finding at saved forces'],[
        ['Column','1,400 square through S12, then 1,300 square','Axial 0.95409 and axial–bending 0.94555 with allowances.'],
        ['Receiver','950 × 1,150 steel box, 90 flanges and 60 webs','Maximum 0.93323 across 56. Zero compression credit.'],
        ['Brace','CHS 482.6 × 21 where fitted','Compression 0.96532. Proposed diameter only.'],
        ['Coupling','Steel I, 1,200 deep with 360 flanges','Section bound 0.97953. Seat 1.48609. Do not adopt.'],
        ['Wall','600 gross with one embedded plate','Shared nodes enforce ideal bond. Lower plates show evidence of yielding.'],
        ['Damper','Cd 5,200, α 0.4 at both levels','Retain as comparison input. Revised M4 and M6 responses are missing.']])
    doc.add_heading('How to use these results',2)
    para('The plots describe the existing building models. The numerical options reuse saved forces and cannot show how new mass, stiffness, yielding or load transfer would redistribute those forces. No new trial was run. No change to the production model follows from this review.')
    note('The evidence comprises 48 P36 windows, nine revised windows and two separate axial-stiffness sensitivities. Three incomplete attempts are excluded. Some checks use smaller subsets explicitly identified below. The evidence includes repeated motions across layouts, not 59 independent earthquakes.')
    page('Columns on the 6 m grid')
    para('Column 1010 reached 49,543 kN at 47.1225 s in M5 L5R40 Gorkha XY. The project compares compression against 0.40 fck Ag. Increasing the cage alone cannot reduce this gross stress ratio. At S1, retaining M45 would give 1.40429 even with 1,400 mm sides.')
    _table(doc,[1,1,1,1.1,1.2,1.2],['Storey','Side mm','Grade','Bars','Axial*','PMM*'],
        [[a,b,c,d,e,f] for a,b,c,d,e,f in [
            ('1–5','1,400','M70','56Ø40','0.95409','0.80843'),
            ('6–12','1,400','M65','56Ø40','0.91436','0.83675'),
            ('13–14','1,300','M45','52Ø40','0.85896','0.94555'),
            ('15–25','1,300','M45','28Ø40','0.70785','0.90922')]])
    note('* Each column shows its own maximum across the nine revised windows and indicated storeys. Add up to 324 kN of column self-weight, then increase actions by 5%. PMM combines axial load and biaxial moments and uses the 0.002 strain sensitivity. Envelopes bound ends without synchronized forces.')
    doc.add_heading('Where the margins are small',2)
    para('The S1 strength requirement rises from 63.19 to 66.79 MPa with the allowance. M65 gives 1.02748 there. M70 lowers it to 0.95409. At S12 the proposed M65 section gives axial 0.72802 and PMM 0.83675. The 1,150 mm deep transition beam uses the full quarter-clear-span allowance at S12.')
    para('M3 Loma Prieta XY controls the S14 PMM bound. The 40Ø40 option reaches 1.11913 with the allowance. Moving to 52Ø40 reduces it to 0.94555 but leaves 48.3 mm nominal clear spacing and 3.87% longitudinal steel. The upper 28Ø40 group covers columns 193 and 199.')
    para('Assume Ø16 links at 75 mm with eight effective legs each way. The peak steel-only shear ratio with allowance is 0.51668. Confinement demand reaches 0.78739. Keep the Ø40 longitudinal bar limit. Verify the transverse layout and high-strength concrete response before adopting the schedule.')
    note('NBC 105:2025 Annex A governs the project geometry checks. The 0.40 comparison and 5% allowance are supplementary. IS 16700 Annex C informs the high-strength material caution. See AxialSchedule54 and README_axial.')
    page('Receivers with a buckled compression leg')
    para('At S13 and S25, check the full tension leg with zero compression from the other brace. For a 482.6 × 21 mm CHS the resulting vertical action is 10,308 kN and horizontal action is 8,138 kN. Apply the full horizontal action to one receiver and include vertical and transverse offsets of 575 and 25 mm.')
    _table(doc,[2.65,1.37,1.17,1.31],['Receiver, mm','CHS mm','Peak use','Above 1'],[
        ['RC, 1,150 square','482.6 × 21','Over 1','56 / 56'],
        ['Steel box, 75 / 45','482.6 × 21','1.12634','54 / 56'],
        ['Steel box, 90 / 60','482.6 × 21','0.93323','0 / 56'],
        ['Steel box, 90 / 60','457 × 22','0.92262','0 / 56']])
    note('The boxes are 950 wide by 1,150 deep. The two numbers are flange and web thickness. The RC row is a lower-bound shear check. Steel rows include biaxial bending, axial, shear, torsion, stability and combined stress comparisons. See ReceiverBox54 and ReceiverCases54.')
    para('Beam 331 at S13 controls. With 1,300 mm supports the larger CHS gives 0.93189. The 1,400 mm support sensitivity gives 0.93323. The 90/60 box weighs 2,256 kg/m, about 13.54 tonnes over 6 m. Its gross line weight is about 5.18 kN/m below the solid RC section it replaces. This comparison assumes 345 MPa steel even in the thick flanges.')
    doc.add_heading('What the attached report changes',2)
    para('Roeder and colleagues studied steel chevron frames that allow beam yielding. Their analysis retains beam axial action. The greatest savings occurred at larger brace slenderness than the present KL/r of about 30. Under the assumed expected brace forces the study comparison does not justify a vertical reduction here. The zero case retains no residual compression credit.')
    para('Keep 650 × 1,050 mm typical beams. Keep the S12 transition schedule, the two 900 × 1,150 mm non-receivers on S13 and the two typical beams on S25. The prior S14 bending ratio of 0.94374 gives little basis for trimming upper sections.')
    note('Roeder et al., AISC FRR 2019-08, pp. 12 and 44–49. See README_receiver for how the separate research cases differ from the zero-credit comparison.')
    page('Steel coupling beams in a 600 mm wall')
    para('The original 600 × 1,500 mm RC beam has a 2,000 mm clear span. M2 Loma Prieta XY reached 0.19275 of the hinge rotation screen, 1.14945 of diagonal shear strength and 1.47899 in the sampled combined comparison. These limits answer different questions.')
    _table(doc,[2.39,1,1,1,1.11],['I section, mm','Signed','Bound','Elastic','Seat mm'],[
        ['1,100 × 350 × 30 × 48','1.40570','1.48301','0.91319','2,508'],
        ['1,150 × 360 × 30 × 70','1.00731','1.06466','0.69551','2,501'],
        ['1,200 × 360 × 30 × 75','0.92558','0.97953','0.66901','2,576']])
    note('Depth × flange width × web × flange thickness. The comparison covers 1,790,900 signed member samples, separate component bounds and 46,200 elastic faces. The existing RC hinge backbone limits the saved actions.')
    doc.add_heading('Why the 1,200 mm I section remains open',2)
    para('The section carries 5,868 kN design shear against a saved peak of 5,101 kN. The expected transfer is higher at 7,890 kN. Only 1,920 mm of seat remains after the end allowances. This seat develops 5,309 kN, leaving a 656 mm shortfall in required embedment.')
    para('All 700 opening assignments across seven layouts have a 2 m outer pier and a shared 4 m pier. The inner seats together would need 5.15 m. A centered I section also intersects the continuous wall plate. Even a 45 MPa cylinder sensitivity requires 2,459 mm. Encasing the same steel section leaves the geometric conflict.')
    para('Retain the existing RC hinge for interpreting these results. A different force path into the jamb is needed to study a steel beam while keeping the 600 mm wall. A steel or composite hinge curve cannot be inferred from an RC hinge history.')
    note('ANSI/AISC 341-22 H4–H6, particularly H5-1M, supplies a supplementary comparison with f′c = 36 MPa. No full system classification is assumed. See SteelTransfer and README_steel.')
    page('Plate response and composite action')
    para('Each model has 3,200 J2 steel shells on the same four ordered nodes as the corresponding RC wall elements. The RC and plate thicknesses sum to 600 mm. The revised walls use 55 mm steel on S1–5 and 36 mm above. Pinching4 hinges and elastic arms connect to the wall through embedded nodes. This represents ideal compatibility with no interface slip law.')
    fig('wall','Figure 1. M2 T1, Loma Prieta XY. Upper left shows a local RC panel. The other three panels refer to the X6 base cut over 6–8 m. Mean strain is a width-weighted estimate from RC panel edges. The plate stress is the signed cut average. A hollow circle marks the first point and a red dot marks the largest absolute ordinate in each loop.')
    para('At 8.535 s this cut carried −4,111 kN, including −3,956 kN from steel and −156 kN from RC, with zero link action at this cut. Unrounded signed shares are 96.21% and 3.79%. M5 B21 Gorkha XY at its own peak gave 33.2% steel. The split varies with location and time.')
    note('Across 3,375 cut histories and 23,972 saved states, the total less RC, steel and link components closed within 2 × 10⁻¹⁰ kN or kN·m. This checks arithmetic on a common force recovery, not independent external equilibrium.')
    page('What establishes plate nonlinearity?')
    para('The archived input uses ASDShellQ4 with a three-layer PlateFiber section and J2 plasticity. The steel has E = 200 GPa, Poisson ratio 0.30 and initial and saturated yield strength 345 MPa with zero linear hardening. Merely assigning this law does not show that a particular shell yielded.')
    _table(doc,[2.48,1.16,1.43,1.43],['Series','Windows*','Flags*','Max ratio'],[
        ['P36 benchmark','43 / 48','870','1.54057'],
        ['Common T1','4 / 4','15','1.20141'],
        ['M5 original T1','0 / 1','0','0.98720'],
        ['M5 L5R40','2 / 3','16','1.20697'],
        ['M5 B21','0 / 1','0','0.97982'],
        ['EA1 sensitivity','1 / 2','2','1.02989']])
    note('* Windows with a strain outside the elastic domain. Each flagged shell counts once per window. Repeated shells in different runs are not distinct physical plates. The largest ratio occurred at S1, shell 8006426, P36 M5 Kocaeli XY.')
    doc.add_heading('A one-sided test using saved strains',2)
    para('For virgin plane-stress elasticity, maximize |σ₁ − νσ₂| / E subject to the von Mises yield surface. This gives an absolute normal strain limit of (Fy/E) √[4(1 − ν + ν²)/3] = 0.00177040. The pure shear strain bound is Fy/(√3 G) = 0.00258942. Each independent component is checked against its own bound with a relative guard of 0.0001.')
    para('All 903 flags came from normal strain. M2 T1 reached 0.002073 at shell 8009562. Its shear strain was below the pure shear limit. A value below both bounds leaves the multiaxial state inconclusive. The recorder saved separate extrema, so no time, plastic strain or local plate energy is assigned to these flags.')
    doc.add_heading('What remains open',2)
    para('The separate plate interaction reference peaked at 1.64333 in M5 L5R40 Kocaeli XY. At the same saved actions, 80, 70, 65, 55, 55, 40 and 40 mm on S1–7 with 36 mm above gives 0.86956 nominal and 0.99188 with 335 MPa and 5% higher actions. This is a sensitivity only. A change in plate thickness changes both RC area and force distribution.')
    note('See Plate54, BeyondElastic54 and Review 52 WallLevels52. The shell strain bound and the section interaction reference have different meanings.')
    page('Where the plate response changes')
    para('M5 Kocaeli XY shows the clearest change at the base. The P36 cut has a marked difference between loading and unloading. The L5R40 average is nearly linear even though some individual shell strains exceed the elastic bound. A mean curve can hide local yielding.')
    fig('kocaeli','Figure 1b. X6 base cut from 6 to 8 m. Top row shows mean steel stress. Bottom row uses the entire 600 mm wall area. Each column uses its own saved loading sequence. The two models also differ in frame sections and reinforcement.')
    para('At 4.265 s the sampled P36 steel cut reached 386.96 MPa in tension at 2.292‰ mean RC strain. L5R40 reached 339.61 MPa at 4.245 s and 1.617‰. These are gross cut averages. Comparing one normal component directly with a uniaxial yield stress would ignore the biaxial stress state.')
    note('Shell 8006426 lies in the same pier between x = 6.0 and 6.4 m at y = 6 m. Its peak normal strain was 0.002727 in P36 and 0.002044 in L5R40. The separate maximum-strain recorder does not identify the instant of either local peak.')
    page('Beam and column response')
    para('The 59 inventories report nonlinear fibre assignments to 3,300 beam segments and 450 columns per window. The figure selects the end with the largest sampled absolute moment in each family from M2 T1 Loma Prieta XY. The histories include the initial gravity state.')
    fig('frame','Figure 2. Top panels show local end moment and chord rotation at the same saved time. The labels identify the source member, element, end and axis. Bottom panels compare equivalent gross bending quantities. Local bar and concrete stresses cannot be recovered from this plot.')
    para('The beam is 1,100 × 1,150 mm and the column is 1,300 mm square in this record. The lower curves use κh/2 and 6M/(bh²), reversing the end-I force for an internal section moment. Axial stress, cracking and section redistribution are excluded from the nominal transformation.')
    note('The frame sampling interval is about 0.02 s. Peaks between samples can be missed. The beam axial scale is 10⁻⁵ in 57 windows. Two EA1 windows retain full axial stiffness. Results for the reduced axial model do not establish receiver axial capacity.')
    page('Coupling hinge and bowed brace')
    para('A coupling hinge and a buckling brace need different response measures. Both plots use the time sequence of accepted steps. The RC beam at left belongs to M2 T1 Loma Prieta XY. The CHS brace at right belongs to M5 B21 Gorkha XY.')
    fig('links','Figure 3. L833 had the largest absolute hinge slip in the selected M2 interval. B1236 had the largest compression in B21. The two traces come from different earthquakes. The brace uses a pinned-end idealization with internal bending and initial camber.')
    para('L833 reached 13.51 mm slip. The nominal shear stress uses the full 600 × 1,500 mm area and the slip ratio uses a 2 m span. Neither is a diagonal bar response. The coupling arms remain elastic while the hinge carries cyclic nonlinearity.')
    para('Brace B1236 reached 8,568 kN compression at 47.0175 s. Its compression reference was 1.19693. The lower right plot divides axial force by gross tube area and chord extension by length. Bowing contributes to that extension. Local steel strain and buckling damage are separate quantities.')
    note('The proposed CHS 482.6 × 21 section and the proposed steel box have no saved earthquake curves. The figure shows CHS 406.4 × 21 as installed in B21.')
    page('Damper and building response')
    para('M2 T1 uses 20 dampers at S13 and no steel braces. A nonlinear viscous device is characterized by force, stroke and velocity. There is no solid material gauge length or stress area assigned to the dashpot.')
    fig('building','Figure 4. M2 T1 Loma Prieta XY, device 710013 on frame 1232. The lower plots use the global roof and base channels. A loop is a response trace under this loading path. Its area is not used here as a measure of dissipation.')
    para('The device reached 1,818.55 kN and 24.56 mm terminal movement. The building reached 516.7 mm and 637.8 mm absolute roof movement in X and Y. Terminal travel includes elastic movement. The archived device sign is unverified, so the recorded sign is retained without a work calculation.')
    note('Retain Cd = 5,200 kN/(m/s)⁰·⁴, α = 0.4 and series stiffness about 362,478 kN/m for comparison. The project uses 3,000 kN and ±125 mm as provisional screens. These inputs and limits are unchanged.')
    page('Which motion governs the dampers?')
    para('The strongest saved P36 force histories differ by layout. M2 and M4 are governed by Kocaeli XY. M6 has its largest force at S25 under Loma Prieta XY. Each curve follows one force-governing device, so its travel may differ from the largest travel across all devices.')
    fig('fvd','Figure 5. Blue curves show the P36 controls. Green shows the single completed revised M2 building interval. The axes are common to the four plots. M4 and M6 lack matching revised building histories.')
    _table(doc,[1.62,1.8,1.48,1.60],['P36 layout','Force motion','Force kN','Piston mm'],[
        ['M2   S13','Kocaeli XY','2,101.70','27.72'],['M4   S13','Kocaeli XY','1,936.79','23.62'],
        ['M6   S13','Loma Prieta XY','1,777*','22.15'],['M6   S25','Loma Prieta XY','1,897.24','19.37']])
    note('* Rounded to whole kN. Values are independent maxima from Review 51. The separate reduced full-motion T1 comparison reached 2,306 kN for M2 Kocaeli YX. Preserve the same Cd on both M6 levels. The device count is 20 in M2 and M4 and 40 in M6.')
    page('Reproducibility and limits')
    para('The Excel decision sheet links six checks to numerical source tabs. The workbook includes all 25 column levels, 177 section-window comparisons, 500 receiver options and 3,375 coincident cut peaks. Each comparison is attached to its actual source series.')
    doc.add_heading('Trace files',2)
    para('Curves54.zip contains 600 CSV traces. Filter Trace54 by job, location and response quantity. Use record_s for the original earthquake clock and elapsed_s for the studied interval. Retain row order and the original sampling grid, especially where the adaptive step changed.')
    para('The 53 plate averages use a common pair of signals, the mean strain of six RC wall segments at the base and the normal plate force divided by the steel area. The other six windows saved plate shear alone. Balance54 covers the nine revised histories with complete signed cut states. A signed share above one means another component acts in opposition.')
    para('The new optional probes pair plate layer stress and strain at the same integration point and read RC panels and individual reinforcing fibres separately. Synthetic checks cover channel errors and time ordering. The helper was not connected to a solver. The old envelopes cannot supply these missing local curves.')
    doc.add_heading('Sources and scope',2)
    for line in [
        '1. NBC 105:2025, Annex A §§4.1–4.2. IS 16700:2023, Annex C. These guide the geometry and concrete assumptions.',
        '2. ANSI/AISC 341-22, H4–H6, and ANSI/AISC 360, Chapters E–H. The steel and receiver notes identify the editions, strength factors and exclusions for each comparison.',
        '3. Roeder, Lehman, Berman, Tan, Asada and Sen (2019). Phase III, Chevron Special Concentrically Braced Frames with Beam Yielding. AISC FRR 2019-08.',
        '4. OpenSees ASDShellQ4 and E-SFI-MVLEM-3D. OpenSeesPy J2Plasticity, ViscousDamper, elementRecorder and eleResponse. The Excel Sources sheet gives the links.',
        '5. Project Reviews 51–53, history and model hashes in HistoryInputs54 and Inventory54. The Studio and IFC crosswalk refers to the existing models only.']:
        note(line)
    doc.save(root/'Depth650_Review_54.docx')


if __name__=='__main__':
    _make(Path(sys.argv[1]))
