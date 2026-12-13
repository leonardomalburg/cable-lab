"""Physical limit checks for the round-wire skin-effect reference."""
import math
import unittest
from cable import COPPER_RESISTIVITY, MU0, parameters, line_s
from skin_effect import internal_impedance, line_s_with_skin

class SkinEffectChecks(unittest.TestCase):
    def test_dc_and_low_frequency_limits(self):
        a=.001;rho=COPPER_RESISTIVITY;f=.01
        rdc=rho/(math.pi*a*a)
        z=internal_impedance(f,a)
        self.assertAlmostEqual(internal_impedance(0,a).real,rdc,places=13)
        self.assertAlmostEqual(z.real/rdc,1,places=9)
        self.assertAlmostEqual(z.imag/(2*math.pi*f),MU0/(8*math.pi),places=13)

    def test_high_frequency_surface_impedance_limit(self):
        a=.001;f=1e9;rho=COPPER_RESISTIVITY
        delta=math.sqrt(rho/(math.pi*f*MU0))
        expected=rho/(2*math.pi*a*delta)
        z=internal_impedance(f,a)
        self.assertLess(abs(z.real/expected-1),.01)
        self.assertLess(abs(z.imag/expected-1),.01)

    def test_physical_signs_and_monotonic_resistance(self):
        values=[internal_impedance(f,.001) for f in (1,1e3,1e5,1e6,1e8,1e9)]
        self.assertTrue(all(z.real>0 and z.imag>0 for z in values))
        self.assertTrue(all(a.real<=b.real for a,b in zip(values,values[1:])))

    def test_line_reference_low_frequency_includes_internal_inductance(self):
        f=1.;length=1.;a=.001;h=.02
        r,l,c=parameters(length,a,h)
        expected=line_s(f,length,r,l+MU0/(8*math.pi),c)
        actual=line_s_with_skin(f,length,a,h)
        self.assertLess(max(abs(a-b) for a,b in zip(expected,actual)),1e-10)

    def test_bad_inputs(self):
        for f,a in [(-1,.001),(float('nan'),.001),(1,0)]:
            with self.assertRaises(ValueError):internal_impedance(f,a)

if __name__=='__main__':unittest.main()
