"""Controlled API-boundary tests; not native component or physical validation."""
import sys
import unittest
from types import ModuleType
from unittest.mock import Mock, patch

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


if __name__=='__main__':
    unittest.main()
