"""Controlled API-boundary tests; not native component or physical validation."""
import sys
from pathlib import Path
import unittest
from types import ModuleType
from unittest.mock import Mock, patch

from components.validation import visual_materials as vm
from components.validation.visual_materials import uniaxial, damper_history


class CouponBoundaryTests(unittest.TestCase):
    def fake(self):
        package=ModuleType('openseespy')
        ops=package.opensees=ModuleType('openseespy.opensees')
        for name in ('wipe','uniaxialMaterial','testUniaxialMaterial','setStrain','getStress','getTangent'):
            setattr(ops,name,Mock())
        ops.getStress.return_value=1.
        ops.getTangent.return_value=2.
        return ops,patch.dict(sys.modules,{'openseespy':package,'openseespy.opensees':ops})

    def test_invalid_protocol_does_not_enter_native(self):
        for values in ([],[0.,float('nan')],[float('inf')]):
            with self.subTest(values=values):
                ops,env=self.fake()
                with env,self.assertRaises(ValueError):
                    uniaxial('Steel02',[355.],values)
                ops.wipe.assert_not_called()

    def test_nonfinite_native_response_rejected_and_cleaned(self):
        for channel,value in (('getStress',float('nan')),('getTangent',float('inf'))):
            with self.subTest(channel=channel):
                ops,env=self.fake();getattr(ops,channel).return_value=value
                with env,self.assertRaisesRegex(ValueError,'Nonfinite native coupon response'):
                    uniaxial('Steel02',[355.],[0.,.001])
                self.assertEqual(ops.wipe.call_count,2)
                self.assertEqual(ops.setStrain.call_count,1)

    def test_native_failure_cleans_domain(self):
        for channel in ('uniaxialMaterial','setStrain'):
            with self.subTest(channel=channel):
                ops,env=self.fake();getattr(ops,channel).side_effect=RuntimeError('native failure')
                with env,self.assertRaisesRegex(RuntimeError,'native failure'):
                    uniaxial('Steel02',[355.],[0.,.001])
                self.assertEqual(ops.wipe.call_count,2)

    def test_valid_protocol_retains_order_and_response(self):
        ops,env=self.fake()
        with env:
            rows=uniaxial('Steel02',[355.],iter([0.,.001,-.001]))
        self.assertEqual(rows,[dict(step=i,x=x,y=1.,tangent=2.) for i,x in enumerate([0.,.001,-.001])])
        self.assertEqual(ops.wipe.call_count,2)


class DamperBoundaryTests(unittest.TestCase):
    def fake(self):
        package=ModuleType('openseespy')
        ops=package.opensees=ModuleType('openseespy.opensees')
        for name in ('wipe','model','node','fix','mass','uniaxialMaterial','element','timeSeries','pattern','sp','constraints','numberer','system','test','algorithm','integrator','analysis','analyze','getTime','eleResponse','nodeDisp','nodeVel'):
            setattr(ops,name,Mock())
        ops.analyze.return_value=0
        ops.getTime.side_effect=[2.,4.]
        ops.eleResponse.return_value=[0.,1.]
        ops.nodeDisp.return_value=.001
        ops.nodeVel.return_value=.002
        return ops,patch.dict(sys.modules,{'openseespy':package,'openseespy.opensees':ops})

    def test_nonfinite_channels_rejected_and_cleaned(self):
        for channel,value in (('eleResponse',[0.,float('nan')]),('nodeDisp',float('inf')),('nodeVel',float('nan'))):
            with self.subTest(channel=channel):
                ops,env=self.fake();getattr(ops,channel).return_value=value
                with env,self.assertRaisesRegex(ValueError,'Nonfinite native FVD response'):
                    damper_history(300000.,5000.,1.,dt=2.,analytic=True)
                self.assertEqual(ops.wipe.call_count,2)
                self.assertEqual(ops.analyze.call_count,1)

    def test_native_failure_cleans_domain(self):
        for channel in ('model','analyze','eleResponse'):
            with self.subTest(channel=channel):
                ops,env=self.fake()
                if channel=='analyze':ops.analyze.return_value=-3
                else:getattr(ops,channel).side_effect=RuntimeError('native failure')
                with env,self.assertRaises(RuntimeError):
                    damper_history(300000.,5000.,1.,dt=2.,analytic=True)
                self.assertEqual(ops.wipe.call_count,2)

    def test_valid_response_retains_grid(self):
        ops,env=self.fake()
        with env:rows=damper_history(300000.,5000.,1.,dt=2.,analytic=True)
        self.assertEqual([r['time_s'] for r in rows],[0.,2.,4.])
        self.assertEqual(ops.wipe.call_count,2)



class BRBBoundaryTests(unittest.TestCase):
    def fake(self):
        package=ModuleType('openseespy')
        ops=package.opensees=ModuleType('openseespy.opensees')
        for name in ('wipe','model','node','fix','uniaxialMaterial','element','timeSeries','pattern','load','constraints','numberer','system','test','algorithm','integrator','analysis','analyze','eleResponse','nodeDisp'):
            setattr(ops,name,Mock())
        ops.nodeDisp.return_value=0.
        ops.analyze.return_value=0
        ops.eleResponse.return_value=[0.,0.,100.]
        return ops,patch.dict(sys.modules,{'openseespy':package,'openseespy.opensees':ops})

    def run_case(self,env,write):
        with env,patch.object(vm,'uniaxial',return_value=[dict(x=0.,y=0.),dict(x=.001,y=200.)]),patch.object(vm,'write',write):
            return vm.steel(Path('.'),brb=True)

    def test_native_failure_cleans_domain(self):
        for channel in ('model','analyze','eleResponse'):
            with self.subTest(channel=channel):
                ops,env=self.fake();write=Mock()
                if channel=='analyze':ops.analyze.return_value=-1
                else:getattr(ops,channel).side_effect=RuntimeError('native failure')
                with self.assertRaises(RuntimeError):self.run_case(env,write)
                self.assertEqual(ops.wipe.call_count,2)
                write.assert_not_called()

    def test_nonfinite_response_rejected_and_cleaned(self):
        for channel,value in (('nodeDisp',float('nan')),('eleResponse',[0.,0.,float('inf')])):
            with self.subTest(channel=channel):
                ops,env=self.fake();write=Mock();getattr(ops,channel).return_value=value
                with self.assertRaisesRegex(ValueError,'Nonfinite native BRB'):
                    self.run_case(env,write)
                self.assertEqual(ops.wipe.call_count,2)
                write.assert_not_called()

    def test_nonfinite_final_displacement_rejected(self):
        ops,env=self.fake();write=Mock()
        ops.nodeDisp.side_effect=[0.,0.,float('nan')]
        with self.assertRaisesRegex(ValueError,'Nonfinite native BRB displacement'):
            self.run_case(env,write)
        self.assertEqual(ops.wipe.call_count,2)
        write.assert_not_called()

    def test_finite_response_retains_numerical_result(self):
        ops,env=self.fake();write=Mock();result=self.run_case(env,write)
        self.assertEqual(ops.wipe.call_count,2)
        self.assertEqual(result['checks']['coupon_vs_corotTruss_max_error_kN'],300.)
        self.assertEqual([r['native_corotTruss_force_kN'] for r in write.call_args.args[1]],[100.,100.])

if __name__=='__main__':
    unittest.main()
