"""Run from the repository root using python -B path/to/test_checks.py."""
from pathlib import Path
import math, unittest
import numpy as np
from unittest.mock import patch
import check as c
from methods import wall_cases

class Checks(unittest.TestCase):
    def test_selective_assignment(self):
        cfg=dict(beam_widths_mm={str(i):650 for i in range(750)},beam_depths_mm={str(i):1050 for i in range(750)})
        cfg['beam_widths_mm']['37']=1100;cfg['beam_depths_mm']['37']=1150
        self.assertEqual(c.sections_for(cfg)['37'],(1.10,1.15))
        with patch.dict(cfg['beam_depths_mm'],{'37':1050}), self.assertRaises(ValueError):
            c.sections_for(cfg)
        del cfg['beam_depths_mm']['37']
        with self.assertRaises(ValueError):c.sections_for(cfg)

    def test_levels(self):
        self.assertEqual(c.ELEVATIONS[12],48.)
        self.assertEqual(c.ELEVATIONS[13],51.8)
        self.assertEqual(c.ELEVATIONS[24],95.8)
        self.assertEqual(c.ELEVATIONS[25],99.6)
        self.assertEqual(c.level(51.80000001),13)
        with self.assertRaises(ValueError):c.level(52.)
        pier='X6_Z95.8-98.1_X6-8'
        self.assertIn(pier,c.short_ids())
        self.assertIn('X6_Z50.3_gap8-10',c.header_ids())
        self.assertIn('X12_Z98.1_gap14-16',c.header_ids())
        self.assertEqual(len(c.short_ids()),100)
        self.assertEqual(len(c.header_ids()),100)

    def test_measured_edge_widths(self):
        from floors import four_edges
        panel=dict(load_kN_m2=13.8,dead_kN_m2=6.5,live_kN_m2=4.,frequency_Hz=8.,
                   frequency_use=.375,x_m=0.,y_m=0.,z_m=4.)
        out=four_edges(panel,((0,6),(0,6),(4,4)),(.65,.75,.9,.6),(True,False,True,True),3.5)
        self.assertAlmostEqual(out['effective_x_m'],5.415)
        self.assertAlmostEqual(out['effective_y_m'],5.365)
        self.assertEqual(out['outer_direction'],'Y')
        self.assertEqual(out['table_case'],2)

    def test_plate_benchmarks(self):
        from floors import plate
        h=plate(1.,1.,(1,1,1,1),9)
        self.assertAlmostEqual(h['sag'],.004062,delta=.000005)
        self.assertAlmostEqual(h['lambda1'],4*math.pi**4,delta=1.e-4)
        self.assertAlmostEqual(h['mx'],h['my'],delta=1.e-8)
        self.assertAlmostEqual(plate(1.,1.,(2,2,2,2),9)['sag'],.001265,delta=.000005)
        simple=plate(3.7575,5.515,(0,1,1,1),10)
        held=plate(3.7575,5.515,(0,2,2,2),10)
        repeated=plate(3.7575,5.515,(0,1,1,1),7)
        self.assertGreater(simple['sag'],held['sag'])
        self.assertLess(simple['lambda1'],held['lambda1'])
        self.assertAlmostEqual(simple['sag']/repeated['sag'],1.,delta=.001)

    def test_reject_wrong_size_or_study(self):
        cfg=dict(member_scope=dict(study=c.STUDY,layout='M2',hardware_mass=False),
                 roof_trial=dict(reinforcement_trial_MPa=550),outrigger_layout=dict(damped=True),
                 storey_heights_mm=list(c.HEIGHTS_MM),core_trial=dict(resize=dict(beam_m=[.65,1.05])))
        c.validate_scope('M2',cfg)
        with patch.dict(cfg,{'storey_heights_mm':[4000]*25}),self.assertRaises(ValueError):
            c.validate_scope('M2',cfg)
        for part,field,value in [('member_scope','study','Member4000'),('member_scope','hardware_mass',True),
                                 ('core_trial','resize',dict(beam_m=[.8,1.05])),('roof_trial','reinforcement_trial_MPa',500),
                                 ('outrigger_layout','damped',False)]:
            with patch.dict(cfg[part],{field:value}),self.assertRaises(ValueError):
                c.validate_scope('M2',cfg)

    def test_dimension_check(self):
        p=dict(pier='X6_Z0-2.5_X6-8',length_mm=2000,thickness_mm=600,wall_length_mm=12000,net_mm=564,z_m=0)
        r=c.geometry(p)
        self.assertAlmostEqual(r['pier_ratio'],10/3)
        self.assertEqual(r['line_ratio'],20.)
        self.assertTrue(r['local_exception'])
        self.assertEqual(r['length_deficit_mm'],400.)
        self.assertEqual(r['max_thickness_at_fixed_length_mm'],500.)
        self.assertFalse(c.geometry(dict(p,length_mm=2400))['local_exception'])

    def test_beam_span(self):
        row=c.rd.slab_design.design_panel(6.,6.,case=4,thickness=.14,dead=6.5,live=4.,
                                         beam_width=.9,fck=45.,fy=550.)
        self.assertAlmostEqual(row['span_m'],5.215)
        self.assertAlmostEqual(row['strips']['short top']['M_kNm_m'],.047*13.8*5.215**2)
        self.assertAlmostEqual(row['shear_kN_m'],13.8*5.1/2)

    def test_tube(self):
        result=c.tube(5.)
        shorter=c.tube(math.hypot(3.,3.8))
        self.assertAlmostEqual(shorter['workpoint_KL_r']/result['workpoint_KL_r'],math.hypot(3.,3.8)/5.)
        self.assertAlmostEqual(result['workpoint_KL_r'],5000/(406.4**2+366.4**2)**.5*4)
        self.assertAlmostEqual(result['KL_r_limit'],6*math.sqrt(200000/345))
        self.assertLess(result['workpoint_slenderness_use'],1.)
        self.assertAlmostEqual(result['gross_area_mm2'],math.pi*386.4*20)

    def test_reject_unreleased(self):
        with patch.object(c,'ROOT',Path(__file__).parent/'nonexistent'):
            with self.assertRaisesRegex(ValueError,'not released'):
                c.check_case('M0')

    def test_cage_geometry(self):
        for label in c.VARIANTS:
            for level in range(1,26):
                bar=c.cage(level,label)
                self.assertGreaterEqual(bar['nominal_face_cover_mm'],40.)
                if label in ('Cover','Wide'):
                    self.assertGreaterEqual(bar['cover_plus_0p1_deg_mm'],40.)
                n,d=bar['diagonal_bars']
                self.assertEqual(n%2,0)
                self.assertAlmostEqual(bar['diagonal_provided_mm2'],math.pi*d**2*n/4)
                self.assertGreaterEqual(bar['diagonal_bar_pitch_mm'],2*d)
                self.assertLessEqual(bar['hoop_screen'],1.)
                t=bar['diagonal_angle_deg'];area=bar['diagonal_provided_mm2']
                v=1.74*.550*area*math.sin(math.radians(t))
                self.assertAlmostEqual(c.rd.rc.diagonal_steel_mm2(v,0.,fy=550.,angle_deg=t),area)

    def test_spring_and_restraint_are_labelled(self):
        from floors import three_edges
        cases={r['restraint']:r for r in three_edges(6.5,4.,3.5)}
        self.assertLess(cases['HELD']['deflection_use'],1.)
        self.assertGreater(cases['HINGE']['deflection_use'],1.)
        self.assertGreater(cases['Y_SPRING_1']['deflection_use'],cases['Y_SPRING_10']['deflection_use'])
        self.assertTrue(all(r['flexure_use']<1 and r['shear_use']<1 for r in cases.values()))
        self.assertAlmostEqual(cases['HINGE']['outer_M_kNm_m'],13.8*5.515**2/8.)
        rebar={r['restraint']:r for r in three_edges(6.5,4.,3.5,alternate=True)}
        self.assertGreater(cases['Y_HELD']['deflection_use'],1.)
        self.assertLess(rebar['Y_HELD']['deflection_use'],1.)
        self.assertGreater(rebar['HINGE']['deflection_use'],1.)
        self.assertTrue(all(r['flexure_use']<1 and r['shear_use']<1 for r in rebar.values()))
        self.assertAlmostEqual(rebar['HELD']['area_per_face_per_axis_mm2_m'],math.pi*500.)
        self.assertAlmostEqual(rebar['HELD']['inner_area_mm2_m'],math.pi*1000./3.)

    def test_cover_sensitive(self):
        x=c.cage(1,'R96')
        self.assertGreater(x['nominal_face_cover_mm'],40.)
        self.assertAlmostEqual(x['cover_plus_0p1_deg_mm'],38.56114649)
        self.assertGreater(c.cage(1,'Cover')['cover_plus_0p1_deg_mm'],40.)

    def test_method_summary(self):
        a=c.rd.Actions.__new__(c.rd.Actions)
        key='Y6_Z0-4_X6-12'
        a.walls=[dict(kind='PIER',member=key,material='M45',thickness_m=.6,z_low_m=0.,length_m=6.)]
        a.plates={key:(36.,dict(N=.803,V=.703))}
        a.names=['ULS_GRAVITY','ESM_ULS_E_X_PM_PARALLEL_XEplus','ESM_SLS_E_X_PM_PARALLEL_XEplus','MRSM_ULS_E_X_PM_PARALLEL_XEplus','MRSM_SLS_E_X_PM_PARALLEL_XEplus']
        a.signed=[True,True,True,False,False]
        a.wall_g=np.zeros((5,1,2,6))
        a.wall_e=np.zeros_like(a.wall_g)
        a.wall_g[...,0]=-1500.
        a.wall_e[1:,0,:,1]=500.
        a.wall_e[1:,0,:,4]=800.
        a.wall_e[1:,0,:,0]=120.
        a.wall_e[3,0,0,1]=-700.
        a.wall_e[3,0,0,4]=-2500.
        walls=c.rd.design_walls(a,practical=True)
        self.assertEqual(walls[0]['net_mm'],564)
        self.assertAlmostEqual(walls[0]['V_kN'],700)
        re=c.recheck(a,walls)[0]
        self.assertAlmostEqual(walls[0]['bending_use'],re['bending_use'])
        self.assertAlmostEqual(walls[0]['shear_use'],re['shear_use'])
        scores=wall_cases('M0','testing',a,walls,[],'NBC_TABLE_3_1_CRACKED')
        self.assertEqual(len(scores),35)
        for key,group in [('bending_use','RC wall axial and in-plane moment'),('shear_use','RC wall shear')]:
            peak=max((r for r in scores if r['group']==group),key=lambda r:r['peak_use'])
            self.assertEqual(peak['method'],'MRSM_ULS')
            self.assertAlmostEqual(peak['peak_use'],re[key])

    def test_shear_pairing(self):
        from side import paired_shear
        a=c.rd.Actions.__new__(c.rd.Actions)
        a.walls=[dict(member='pier')];a.names=['G','ESM'];a.signed=[True,True]
        a.wall_g=np.zeros((2,1,2,6));a.wall_e=np.zeros_like(a.wall_g)
        a.wall_g[...,0]=-1000.;a.wall_g[...,1]=1000.
        a.wall_e[1,...,0]=1300.;a.wall_e[1,...,1]=-800.
        static=paired_shear(a,'pier',[0],600.,2000.)
        self.assertAlmostEqual(static['paired_use'],1800./(.6*.8*2000*4))
        a.signed[1]=False
        spectrum=paired_shear(a,'pier',[0],600.,2000.)
        self.assertAlmostEqual(spectrum['paired_use'],2*static['paired_use'])

if __name__=='__main__': unittest.main()
