"""Checks for the experimental, single-bend circuit. Not a measurement test."""
import math
import unittest
import numpy as np
import bend_circuit_research as bend
from cable import make_netlist, simulate


class BendCircuitCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dl=-1.636672e-9
        cls.dc=-77.846489e-15
        cls.n=160
        cls.forward=simulate(bend.ladder_with_bend(cls.dl,cls.dc,cls.n))
        cls.zero=simulate(bend.ladder_with_bend(0,0,cls.n))
        cls.straight=simulate(make_netlist(bend.LENGTH,bend.WIRE_RADIUS,bend.HEIGHT,cls.n,bend.START,bend.STOP,30,bend.PORT))

    def test_zero_correction_is_same_as_straight_line(self):
        error=max(max(abs(a[1]-b[1]),abs(a[2]-b[2])) for a,b in zip(self.zero,self.straight))
        self.assertLess(error,1e-6)

    def test_bend_circuit_matches_analytical_cascade(self):
        error=0
        for f,s11,s21 in self.forward:
            ref=bend.reference(f,self.dl,self.dc)
            error=max(error,abs(s11-ref[0,0]),abs(s21-ref[1,0]))
        self.assertLess(error,1e-4)

    def test_two_port_sampled_passivity_and_reciprocity(self):
        n=self.n; port=bend.PORT
        rev=bend.ladder_with_bend(self.dl,self.dc,n)
        rev=(rev.replace(f'Rsrc src n0 {port}',f'Rsrc src n{n} {port}')
             .replace(f'Rload n{n} 0 {port}',f'Rload n0 0 {port}')
             .replace('let s11 = v(n0)-1',f'let s11 = v(n{n})-1')
             .replace(f'let s21 = v(n{n})','let s21 = v(n0)'))
        backward=simulate(rev)
        self.assertEqual(len(backward),len(self.forward))
        for (f,s11,s21),(fb,s22,s12) in zip(self.forward,backward):
            self.assertEqual(f,fb)
            self.assertLess(abs(s21-s12),1e-6)
            maximum=np.linalg.svd(np.array([[s11,s12],[s21,s22]]),compute_uv=False)[0]
            self.assertLessEqual(maximum,1+1e-7)


if __name__ == '__main__':
    unittest.main()
