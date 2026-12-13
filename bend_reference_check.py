"""Research check for Lam (1977), Interaction Note 304, equations 36 and 37.

This is the sharp-corner limit of the two-wire problem. It is not the
rounded-bend model and is not connected to Cable Lab's simulator.
"""
import math

EPSILON_0 = 8.8541878128e-12
MU_0 = 4e-7 * math.pi


def abrupt_two_wire(a, b, angle):
    """Return (delta L, delta C) for a thin wire, in henries and farads."""
    if not (0 < a < b and 0 < angle < math.pi):
        raise ValueError('Require 0 < a < b and an angle between 0 and pi.')
    capacitance = (2 * math.pi * EPSILON_0 * (b - a)
                   / math.log(2 * b / a) ** 2
                   * (1 - angle / math.sin(angle)))
    inductance = (2 * MU_0 * (b - a) / math.pi
                  * (angle / math.tan(angle) - 1))
    return inductance, capacitance


if __name__ == '__main__':
    a, b = 0.001, 0.010
    delta_l, delta_c = abrupt_two_wire(a, b, math.pi / 2)
    normalized = delta_c / (4 * math.pi * EPSILON_0 * b)
    print('Lam abrupt corner, two-wire model, a=1 mm, b=10 mm, angle=90 deg')
    print(f'delta L = {delta_l * 1e9:.6f} nH')
    print(f'delta C = {delta_c * 1e15:.6f} fF')
    print(f'normalized delta C = {normalized:.8f}')
    print('These are formula evaluations, not a measured validation or a rounded bend.')
