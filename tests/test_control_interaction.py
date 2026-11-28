import unittest
import numpy as np
from skell_vst_decompiler.control_interaction import analyze


class TestControlInteraction(unittest.TestCase):
    def setUp(self):
        t = np.arange(4096)/48000
        self.x = np.column_stack((.2*np.sin(2*np.pi*173*t), .12*np.cos(2*np.pi*411*t)))
        self.z = np.roll(self.x, 13, axis=0)
        self.z[:13] = 0

    def fixture(self, fn):
        return np.asarray([[np.stack([fn(a,b), fn(a,b)]) for b in (0,1)] for a in (0,1)])

    def test_additive_controls(self):
        r = analyze(self.fixture(lambda a,b: self.x + a*.3*self.x + b*.2*self.z))
        self.assertEqual(r['status'], 'SCREENED')
        self.assertEqual(r['contrasts']['interaction']['above_resolution'], [False,False])
        self.assertEqual(r['contrasts']['a_at_b0']['above_resolution'], [True,True])

    def test_cascaded_gains_interact_without_nonlinearity(self):
        r = analyze(self.fixture(lambda a,b: self.x*(1+.3*a)*(1+.2*b)))
        np.testing.assert_allclose(r['contrasts']['interaction']['rms'], np.sqrt(np.mean((.06*self.x)**2, axis=0)), atol=1e-15)

    def test_stereo_specific_controls(self):
        r = analyze(self.fixture(lambda a,b: self.x*np.array([1+.2*a,1+.3*b])))
        self.assertEqual(r['contrasts']['a_at_b0']['above_resolution'], [True,False])
        self.assertEqual(r['contrasts']['b_at_a0']['above_resolution'], [False,True])

    def test_filter_then_color(self):
        r = analyze(self.fixture(lambda a,b: np.tanh((1+b)*(self.x+a*.5*self.z))))
        self.assertEqual(r['contrasts']['interaction']['above_resolution'], [True,True])

    def test_repeat_drift_refused(self):
        x = self.fixture(lambda a,b: self.x)
        x[1,1,1,:,0] += .001
        r = analyze(x)
        self.assertEqual(r['status'], 'RECAPTURE_REPEAT_DRIFT')
        self.assertNotIn('contrasts', r)

    def test_headroom_refused(self):
        r = analyze(self.fixture(lambda a,b: 8*self.x))
        self.assertEqual(r['status'], 'REVIEW_HEADROOM')

    def test_below_resolution(self):
        r = analyze(self.fixture(lambda a,b: self.x+a*1e-6))
        self.assertEqual(r['contrasts']['a_at_b0']['above_resolution'], [False,False])

    def test_validation(self):
        x = self.fixture(lambda a,b: self.x)
        for bad in (x[:1], x[:,:,:,:20], x[:,:,:,:,:1], x*np.nan):
            with self.assertRaises(ValueError): analyze(bad)
        with self.assertRaises(ValueError): analyze(x, repeat_limit=.01, effect_floor=.001)


if __name__ == '__main__':
    unittest.main()
