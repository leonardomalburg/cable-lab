"""Experimental reproduction of Lam 1977, Note 304, section V.

Dimensionless units: b=1, epsilon=1. The output is Cd/(4*pi*epsilon*b).
Source: https://ece-research.unm.edu/summa/notes/In/0304.pdf
Uses SciPy; graph reproduction and the inductance remain unverified.
This research calculation is not connected to the app.
"""
import math
from scipy.integrate import quad


def lam_capacitance_ratio(radius, angle, wire_radius=0.1, *, tol=1e-10):
    """Return normalized two-wire capacitance correction, b=epsilon=1."""
    a, b = wire_radius, 1.0
    if not (0 < a < b and radius > 0 and 0 < angle < math.pi):
        raise ValueError('Require 0<a<1, radius>0, 0<angle<pi.')
    lam = math.tan(angle / 2)
    q = 1 + lam * lam
    rootq = math.sqrt(q)
    y0 = radius * math.sin(angle / 2)
    d = 2 * b - a
    kappa = math.pi / math.log(2 * b / a)
    abrupt = (2 * math.pi * (b-a) / math.log(2*b/a)**2
              * (1-angle/math.sin(angle)))
    def integ(f, lo, hi):
        return quad(f, lo, hi, epsabs=tol, epsrel=tol, limit=250)[0]
    def kernel(x, y):
        r2 = x*x + y*y
        return 1/math.sqrt(r2+a*a)-1/math.sqrt(r2+d*d)
    # Equations 53 and 54, and equations 51 and 52 with an analytic
    # integral over their semi-infinite outer coordinate.
    def phi(u,v):
        return 2*math.log((u+math.sqrt(lam*lam*v*v+u*u+a*a))/(u+math.sqrt(lam*lam*v*v+u*u+d*d)))
    g1 = (2*q/math.pi*integ(lambda u: (y0-u)*kernel(rootq*u,0),0,y0)
          +q/math.pi*integ(lambda v: phi(2*y0-v,v)-phi(v,v),0,y0))
    g2 = radius**2/math.pi*integ(lambda u: (angle-u)*kernel(2*radius*math.sin(u/2), 0), 0, angle)
    def tail(x, v):
        # Integrate y from y0 to infinity of kernel(lam*y-x, y-v).
        h = lam*x+v
        proj = q*y0-h
        perp = (x-lam*v)**2
        # asinh differences are stable even if the ray projection is negative
        return (0.5*math.log((perp+q*d*d)/(perp+q*a*a)) - math.asinh(proj/math.sqrt(perp+q*a*a)) + math.asinh(proj/math.sqrt(perp+q*d*d)))/rootq
    g3 = 2*q/math.pi*integ(lambda yp: tail(lam*abs(yp),yp), -y0, y0)
    g4 = 2*radius*rootq/math.pi*integ(lambda t: tail(radius*rootq-radius*math.cos(t),radius*math.sin(t)), -angle/2, angle/2)
    correction = abrupt - 2*kappa*radius*(2*lam-angle)+kappa*kappa*(g1-g2+g3-g4)
    return correction/(4*math.pi*b)


if __name__ == '__main__':
    for r in (2,4):
        print(f'R/b={r}: Cd/(4*pi*eps*b) at 90 degrees = {lam_capacitance_ratio(r,math.pi/2):.8f}')
