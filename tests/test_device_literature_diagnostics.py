"""Analytical checks, not native solver or experimental verification."""
import math
import unittest

from components.sections.devices import (
    brb_glp_turning_points, brb_normalized_work,
    maxwell_fvd_energy_balance, park_ang_component_index,
    convert_fvd_cd_mm_to_m, brb_cumulative_plastic_ductility,
)


class TestDeviceLiteratureDiagnostics(unittest.TestCase):
    def test_glp_qualification_turning_points(self):
        for protocol, amplitudes, ylr in (
            ("GLP-1", [0.002, 0.010, 0.018, 0.024, 0.030, 0.040], 0.50),
            ("GLP-2", [0.002, 0.008, 0.015, 0.020, 0.025, 0.033], 0.60),
        ):
            with self.subTest(protocol=protocol):
                out = brb_glp_turning_points(protocol, yield_strain=0.002,
                                             yielding_length_m=2)
                expected = [0.]
                for a, count in zip(amplitudes, (3, 3, 2, 2, 2, 2)):
                    for _ in range(count):
                        expected.extend((2*a, -2*a, 0.))
                self.assertEqual(out["turning_points_m"], expected)
                self.assertEqual(out["cycles"], 14)
                self.assertEqual(out["reference_ylr"], ylr)
        with self.assertRaises(ValueError):
            brb_glp_turning_points("GLP-2", yield_strain=0.01, yielding_length_m=1)

    def test_maxwell_steady_dashpot_force(self):
        # Constant force implies constant spring extension. All work is heat.
        out = maxwell_fvd_energy_balance([0, 1, 2], [0, 0.1, 0.2],
                                         [0.1]*3, [10]*3,
                                         K_kN_m=1000, Cd_kN_s_m_alpha=100,
                                         alpha=1)
        self.assertAlmostEqual(out["dashpot_dissipation_kN_m"], 2.)
        self.assertAlmostEqual(out["spring_energy_change_kN_m"], 0.)
        self.assertAlmostEqual(out["maxwell_energy_balance_residual_kN_m"], 0.)
        reverse = maxwell_fvd_energy_balance([0, 1, 2], [0, -0.1, -0.2],
                                             [-0.1]*3, [-10]*3,
                                             K_kN_m=1000, Cd_kN_s_m_alpha=100,
                                             alpha=1)
        self.assertAlmostEqual(reverse["dashpot_dissipation_kN_m"], 2.)

    def test_maxwell_nonlinear_units(self):
        # Equal physical velocities in mm/s and m/s give equal forces.
        cd = convert_fvd_cd_mm_to_m(700, 0.3)
        self.assertAlmostEqual(cd * 0.002**0.3, 700 * 2**0.3)
        force = cd * 0.002**0.3
        out = maxwell_fvd_energy_balance([0, 1], [0, 0.002],
                                         [0.002]*2, [force]*2,
                                         K_kN_m=1000, Cd_kN_s_m_alpha=cd,
                                         alpha=0.3)
        self.assertAlmostEqual(out["maxwell_energy_balance_residual_kN_m"], 0.)

    def test_brb_work_and_cpd_are_distinct(self):
        # Closed rectangular idealized loop: 4 kN m work.
        u, f = [-1, -1, 1, 1, -1], [-1, 1, 1, -1, -1]
        out = brb_normalized_work(u, f, yield_force_kN=1, yield_displacement_m=0.5)
        self.assertEqual(out["signed_axial_work_kN_m"], 4)
        self.assertEqual(out["normalized_axial_work"], 8)
        self.assertEqual(out["peak_absolute_total_ductility"], 2)
        self.assertEqual(brb_cumulative_plastic_ductility([0, 0.5, 0], 0.5), 2)

    def test_park_ang_and_invalid_inputs(self):
        self.assertAlmostEqual(park_ang_component_index(
            maximum_deformation=0.1, ultimate_deformation=0.2,
            yield_strength=100, hysteretic_energy=20, beta=0.05), 0.55)
        with self.assertRaises(ValueError):
            park_ang_component_index(maximum_deformation=0.1,
                                     ultimate_deformation=0, yield_strength=100,
                                     hysteretic_energy=20, beta=0.05)
        with self.assertRaises(ValueError):
            brb_normalized_work([0, 1], [0, math.nan],
                                yield_force_kN=1, yield_displacement_m=1)


class TestDeviceIntegrationDiagnostics(unittest.TestCase):
    def test_fatigue_command_requires_explicit_provenance(self):
        from unittest.mock import Mock
        from components.sections.devices import define_brb_fatigue_material
        ops=Mock()
        args=dict(material_tag=12, core_material_tag=11, fatigue_E0=0.2,
                  fatigue_m=-0.5, strain_min=-0.04, strain_max=0.04,
                  citation="illustrative command test; not project calibration",
                  yielding_segment_verified=True)
        define_brb_fatigue_material(ops, **args)
        ops.uniaxialMaterial.assert_called_once_with(
            "Fatigue",12,11,"-E0",0.2,"-m",-0.5,"-min",-0.04,"-max",0.04)
        for change in (dict(citation=""),dict(yielding_segment_verified=False),
                       dict(fatigue_m=0),dict(material_tag=11)):
            with self.assertRaises(ValueError):
                define_brb_fatigue_material(ops, **dict(args,**change))

    def test_harmonic_sizing_linear_limit(self):
        from components.sections.devices import (
            fvd_harmonic_energy_coefficient,size_fvd_harmonic_coefficient)
        a,T=0.04,2.0
        expected=math.pi*(2*math.pi/T)*a*a
        self.assertAlmostEqual(fvd_harmonic_energy_coefficient(
            amplitude_m=a,period_s=T,alpha=1),expected)
        result=size_fvd_harmonic_coefficient(target_supplemental_ratio=0.1,
            peak_modal_energy_kNm=5,dashpot_amplitudes_m=[a,a,0],period_s=T,alpha=1)
        self.assertAlmostEqual(result["Cd_kN_s_m_alpha"]*2*expected,2*math.pi)
        self.assertEqual(result["active_moving_devices"],2)

    def test_recorded_device_summary_literature_metrics(self):
        from components.nonlinear_time_history.device_recording import summarize_device_demands
        rows=[dict(element_tag=1,source_frame="A",device_kind="FVD",time_s=t,
                   relative_velocity_m_s=0.1,relative_displacement_m=0.1*t,
                   signed_force_kN=10.) for t in (0,1,2)]
        catalog=[dict(tag=1,parameters=dict(K=1000,Cd=100,alpha=1))]
        out=summarize_device_demands(rows,device_catalog=catalog)[0]
        self.assertAlmostEqual(out["maxwell_dashpot_energy_estimate_kNm"],2)
        self.assertAlmostEqual(out["maxwell_energy_residual_kNm"],0)
        self.assertFalse(out["energy_sign_approved"])
        invalid=[dict(tag=1,parameters=dict(K=0,Cd=100,alpha=1))]
        out=summarize_device_demands(rows,device_catalog=invalid)[0]
        self.assertIsNone(out["maxwell_dashpot_energy_estimate_kNm"])
        self.assertIn("DIAGNOSTIC REJECTED",out["literature_diagnostic_status"])

    def test_brb_incremental_metrics_preserve_unqualified_status(self):
        from components.nonlinear_time_history.device_recording import summarize_device_demands
        rows=[dict(element_tag=2,source_frame="B",device_kind="BRB",time_s=t,
                   relative_velocity_m_s=0.1,relative_displacement_m=0.1*t,
                   signed_force_kN=10.) for t in (0,1,2)]
        cat=[dict(tag=2,parameters=dict(yield_force_kN=10,yield_displacement_m=0.1))]
        result=summarize_device_demands(rows,device_catalog=cat)[0]
        self.assertAlmostEqual(result["brb_normalized_incremental_axial_work"],2)
        self.assertAlmostEqual(result["brb_peak_incremental_total_ductility"],2)
        self.assertFalse(result["fatigue_validated"])
        self.assertIsNone(result["maxwell_dashpot_energy_estimate_kNm"])


class TestFatigueMapping(unittest.TestCase):
    """Command-path integration only; no specimen or building qualification."""

    def _selection(self, enabled=True):
        return dict(target="BRB_STEEL02", citation="Illustrative test",
            parameters=dict(core_area=.001,Fy=350000.,E0=2e8,b=.01,R0=20.,
                cR1=.925,cR2=.15,a1=.04,a2=1.,a3=.02,a4=1.,
                weight_reviewed=True,
                fatigue=dict(enabled=enabled,E0=.2,m=-.5,strain_min=-.05,
                    strain_max=.05,yielding_length_m=1.,
                    yielding_segment_verified=True,citation="Illustrative test")))

    def test_mapping_legacy_and_wrapped(self):
        from unittest.mock import Mock
        from components.sections.mapping_audit import add_device
        for enabled in (False,True):
            ops=Mock()
            ops.nodeCoord.side_effect=lambda n: [float(n-1),0.,0.]
            selection=self._selection(enabled)
            result=add_device(ops,100001,dict(nodes=[1,2]),selection)
            self.assertEqual(ops.uniaxialMaterial.call_args_list[0].args[0],"Steel02")
            if enabled:
                self.assertEqual(ops.uniaxialMaterial.call_args_list[1].args[:3],
                                 ("Fatigue",1900100001,1000001))
                self.assertEqual(result["fatigue_model"],"Fatigue")
                self.assertEqual(ops.element.call_args.args[-1],1900100001)
            else:
                self.assertEqual(ops.uniaxialMaterial.call_count,1)
                self.assertEqual(ops.element.call_args.args[-1],1000001)

    def test_wrong_geometry_rejected_before_solver_material(self):
        from unittest.mock import Mock
        from components.sections.mapping_audit import add_device
        ops=Mock()
        ops.nodeCoord.side_effect=lambda n: [2.*(n-1),0.,0.]
        with self.assertRaisesRegex(ValueError,"yielding length"):
            add_device(ops,100001,dict(nodes=[1,2]),self._selection())
        ops.uniaxialMaterial.assert_not_called()
        ops.element.assert_not_called()

    def test_unverified_or_malformed_fatigue_rejected(self):
        from components.sections.mapping_audit import validate_device
        for key,value in (("enabled","yes"),("E0",True),("m",0.),
                          ("citation",""),("yielding_segment_verified",False)):
            selection=self._selection()
            selection["parameters"]["fatigue"][key]=value
            with self.assertRaises(ValueError):
                validate_device(selection)

    def test_native_fatigue_recorder_channels(self):
        from unittest.mock import Mock
        from components.nonlinear_time_history.device_recording import device_sample,summarize_device_demands
        ops=Mock()
        ops.nodeDisp.side_effect=lambda n: [0.01*(n-1),0.,0.]
        ops.nodeVel.side_effect=lambda n: [0.1*(n-1),0.,0.]
        ops.getTime.return_value=1.
        ops.eleResponse.side_effect=lambda tag,*args: {
            ("axialForce",):[300.],("material","strain"):[.01],
            ("material","damage"):[.2]}[args]
        device=dict(tag=100001,kind="BRB",source_frame="B",node_i=1,node_j=2,
                    parameters=self._selection()["parameters"])
        row=device_sample(ops,device,{"1":[0,0,0],"2":[1,0,0]},0.)
        self.assertEqual(row["brb_native_fatigue_damage"],.2)
        result=summarize_device_demands([row],device_catalog=[device])[0]
        self.assertEqual(result["brb_peak_abs_native_core_strain"],.01)
        self.assertEqual(result["fatigue_samples_available"],1)
        self.assertFalse(result["fatigue_validated"])
        ops.eleResponse.side_effect=lambda tag,*args: [300.] if args==("axialForce",) else []
        missing=device_sample(ops,device,{"1":[0,0,0],"2":[1,0,0]},0.)
        self.assertIsNone(missing["brb_native_fatigue_damage"])
        result=summarize_device_demands([missing],device_catalog=[device])[0]
        self.assertEqual(result["fatigue_recorder_status"],"INCOMPLETE NATIVE FATIGUE RESPONSE")


class TestFiniteMaxwellScreen(unittest.TestCase):
    def test_linear_periodic_exact_solution(self):
        from components.sections.devices import maxwell_harmonic_cycle
        A,T,K,Cd=.03,2.,2500.,150.
        w=2*math.pi/T
        # Complex series stiffness k*=K*(i*w*Cd)/(K+i*w*Cd).
        expected_heat=math.pi*A*A*K*K*w*Cd/(K*K+(w*Cd)**2)
        expected_force=A*K*w*Cd/math.hypot(K,w*Cd)
        out=maxwell_harmonic_cycle(amplitude_m=A,period_s=T,K_kN_m=K,
                                 Cd_kN_s_m_alpha=Cd,alpha=1.)
        self.assertAlmostEqual(out["cycle_heat_kNm"]/expected_heat,1.,delta=1e-7)
        self.assertAlmostEqual(out["peak_sampled_force_kN"]/expected_force,1.,delta=1e-5)
        self.assertLess(out["relative_energy_residual"],1e-7)
        self.assertLess(out["periodic_force_residual_kN"],1e-6)

    def test_nonlinear_periodic_and_refinement(self):
        from components.sections.devices import maxwell_harmonic_cycle
        p=dict(amplitude_m=.04,period_s=3.,K_kN_m=25000.,Cd_kN_s_m_alpha=369.,alpha=.3)
        a=maxwell_harmonic_cycle(**p,samples=360)
        b=maxwell_harmonic_cycle(**p,samples=720,rtol=1e-10,atol=1e-12)
        self.assertGreater(a["cycle_heat_kNm"],0.)
        self.assertAlmostEqual(a["cycle_heat_kNm"]/b["cycle_heat_kNm"],1.,delta=1e-6)
        self.assertLess(b["relative_energy_residual"],1e-7)
        self.assertGreaterEqual(b["peak_sampled_force_kN"],a["peak_sampled_force_kN"]*(1-1e-7))

    def test_candidate_selection_rejects_wrong_or_missing_cases(self):
        from components.sections.devices import select_fvd_response_candidates
        import copy
        fingerprints={"Kobe_XY":"a"*64,"Kobe_YX":"b"*64}
        rows=[dict(case_id=k,ground_motion_sha256=v,full_duration_accepted=True,
                   drift_ratio=.01,torsion_ratio=1.1,acceleration_m_s2=2.,
                   force_utilization=.8,stroke_utilization=.7,velocity_utilization=.9)
              for k,v in fingerprints.items()]
        def candidate(cid,cost,change=None):
            cases=copy.deepcopy(rows)
            if change: change(cases)
            return dict(candidate_id=cid,cost=cost,cases=cases)
        candidates=[candidate("wrong",1,lambda c:c[0].update(ground_motion_sha256="c"*64)),
                    candidate("short",2,lambda c:c[0].update(full_duration_accepted=False)),
                    candidate("missing",3,lambda c:c.pop()),
                    candidate("capacity",4,lambda c:c[0].update(stroke_utilization=1.01)),
                    candidate("larger_cost",20),candidate("least_cost",10)]
        out=select_fvd_response_candidates(candidates,required_case_fingerprints=fingerprints,
                maximum_drift_ratio=.02,maximum_torsion_ratio=1.2,maximum_acceleration_m_s2=3.)
        self.assertEqual(out["selected"]["candidate_id"],"least_cost")
        self.assertEqual(len(out["rejected"]),4)


if __name__ == "__main__":
    unittest.main()
