"""Compare equal-length conductor routes using the same experimental PEEC model.

Run: python portfolio_analysis.py
Numerical model comparison only; it is not measurement validation.
"""
import math
import numpy as np
from cablelab_peec.geometry import Straight, Bend, MeshOptions, build_route
from cablelab_peec.model import build_model


def examples():
    radius = .02
    length = .6 + math.pi * radius / 2
    u_return = length - .3 - math.pi * radius
    return {
        'straight': [Straight(length)],
        '90-degree bend': [Straight(.3), Bend(radius), Straight(.3)],
        'U-shaped return': [Straight(.3), Bend(radius), Bend(radius), Straight(u_return)],
    }


def main():
    f = np.array([1e6, 10e6, 100e6])
    print('Wire radius 1 mm; height 10 mm; bend radius 20 mm; equal path length; 50-ohm ports')
    print('Route,mesh,segments,frequency_MHz,S11_real,S11_imag,S21_real,S21_imag')
    for name, blocks in examples().items():
        results = []
        for chords, dmax in [(4, .04), (8, .02)]:
            mesh = build_route(blocks, .001, .01, MeshOptions(chords_per_90=chords, dmax=dmax))
            model = build_model(mesh)
            s = model.S(f)
            results.append(s)
            for hz, matrix in zip(f, s):
                z11, z21 = matrix[0, 0], matrix[1, 0]
                print(f'{name},{chords}/{dmax:g},{mesh.N},{hz/1e6:g},{z11.real:.7f},{z11.imag:.7f},{z21.real:.7f},{z21.imag:.7f}')
        print(f'{name}: max complex S11/S21 difference between meshes = '
              f'{max(np.max(abs(results[1][:,0,0]-results[0][:,0,0])), np.max(abs(results[1][:,1,0]-results[0][:,1,0]))):.3g}')


if __name__ == '__main__':
    main()
