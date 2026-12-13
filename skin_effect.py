"""Internal impedance of an isolated solid round conductor.

Frequency-domain research reference. The surface-current assumption is
axisymmetric: nearby conductors and the ground-plane proximity effect are
not included. It is not a broadband SPICE implementation.
"""
import cmath
import math
from scipy.special import ive
from cable import COPPER_RESISTIVITY, MU0, line_s, parameters


def internal_impedance(frequency, radius, resistivity=COPPER_RESISTIVITY, permeability=MU0):
    """Return complex series impedance per metre for the e^(+j omega t) convention."""
    vals=(frequency,radius,resistivity,permeability)
    if not all(math.isfinite(x) for x in vals) or frequency<0 or min(radius,resistivity,permeability)<=0:
        raise ValueError('Frequency must be non-negative; radius, resistivity and permeability must be positive and finite.')
    rdc=resistivity/(math.pi*radius**2)
    if frequency==0:
        return complex(rdc,0)
    omega=2*math.pi*frequency
    k=cmath.sqrt(1j*omega*permeability/resistivity)
    z=k*radius
    # The low-argument series avoids cancellation and Bessel underflow.
    if abs(z)<1e-3:
        return rdc*(1+z*z/8-z**4/192)
    # Both ive functions share the same exponential scale, which cancels.
    return (resistivity*k/(2*math.pi*radius))*ive(0,z)/ive(1,z)


def line_s_with_skin(frequency,length,radius,height,port=50):
    """Analytical uniform line with conductor skin effect and ideal plane."""
    if frequency<=0:
        raise ValueError('S-parameter reference requires a positive frequency.')
    _,l_ext,c=parameters(length,radius,height)
    zint=internal_impedance(frequency,radius)
    # line_s expects R and L; use Re(Zint) and Im(Zint)/omega.
    return line_s(frequency,length,zint.real,l_ext+zint.imag/(2*math.pi*frequency),c,port)
