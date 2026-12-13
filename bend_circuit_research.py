"""One provisional bend in a straight-line ladder; research check only.

Lam's two-wire geometry is mapped to a wire above an ideal plane by image
symmetry: V_pair=2*V_plane for the same current and conductor charge.
Hence L_plane=L_pair/2 and C_plane=2*C_pair. The lumped values below are
corrections relative to a uniform line of the same total length. Only this
symmetric example is tested. It is not a measured validation.
"""
import cmath
import math
import numpy as np
from bend_lam_research import lam_capacitance_ratio
from bend_inductance_research import calc
from cable import EPS0, MU0, make_netlist, parameters, simulate

HEIGHT = .01
WIRE_RADIUS = .001
BEND_RADIUS = .02
FLANK = .30
LENGTH = 2*FLANK + math.pi*BEND_RADIUS/2
N = 160
START, STOP = 1e5, 1e8
PORT = 50


def ladder_with_bend(delta_l, delta_c, sections=None):
    if sections is None: sections=N
    circuit = make_netlist(LENGTH,WIRE_RADIUS,HEIGHT,sections,START,STOP,30,PORT)
    i = sections//2-1
    old = f'Lwire{i} mid{i} n{i+1} '
    new = f'Lwire{i} mid{i} bend0 '
    if old not in circuit:
        raise ValueError('Could not locate midpoint')
    circuit = circuit.replace(old, new, 1)
    additions = (f'Lbend1 bend0 bendmid {delta_l/2:.16g}\n'
                 f'Cbend bendmid 0 {delta_c:.16g}\n'
                 f'Lbend2 bendmid n{i+1} {delta_l/2:.16g}\n')
    return circuit.replace('.control\n', additions+'.control\n', 1)


def line_matrix(frequency, length, r, l, c):
    w=2*math.pi*frequency
    z=r+1j*w*l
    y=1j*w*c
    gamma=cmath.sqrt(z*y)
    zc=cmath.sqrt(z/y)
    a=cmath.cosh(gamma*length)
    sh=cmath.sinh(gamma*length)
    return np.array([[a,zc*sh],[sh/zc,a]],dtype=complex)


def reference(frequency, dl, dc):
    r,l,c=parameters(LENGTH,WIRE_RADIUS,HEIGHT)
    section=line_matrix(frequency,LENGTH/2,r,l,c)
    w=2*math.pi*frequency
    series=np.array([[1,1j*w*dl/2],[0,1]],dtype=complex)
    shunt=np.array([[1,0],[1j*w*dc,1]],dtype=complex)
    matrix=section@series@shunt@series@section
    a,b,c,d=matrix.flat
    denominator=a+b/PORT+c*PORT+d
    s11=(a+b/PORT-c*PORT-d)/denominator
    s21=2/denominator
    s22=(-a+b/PORT-c*PORT+d)/denominator
    s12=2*np.linalg.det(matrix)/denominator
    return np.array([[s11,s12],[s21,s22]])


def main():
    # Normalized outputs use b=height; finite-wire inductance has 200b leads.
    two_wire_l=calc(BEND_RADIUS/HEIGHT,200,n=800)*2*MU0*HEIGHT
    two_wire_c=lam_capacitance_ratio(BEND_RADIUS/HEIGHT,math.pi/2)*4*math.pi*EPS0*HEIGHT
    dl=two_wire_l/2
    dc=two_wire_c*2
    print(f'Wire-plane correction: delta L={dl*1e9:.6f} nH; delta C={dc*1e15:.6f} fF')
    print(f'Total physical length {LENGTH:.9f} m; {N} ladder sections')
    bent=simulate(ladder_with_bend(dl,dc))
    reverse=ladder_with_bend(dl,dc)
    reverse=(reverse.replace(f'Rsrc src n0 {PORT}',f'Rsrc src n{N} {PORT}')
             .replace(f'Rload n{N} 0 {PORT}',f'Rload n0 0 {PORT}')
             .replace('let s11 = v(n0)-1',f'let s11 = v(n{N})-1')
             .replace(f'let s21 = v(n{N})','let s21 = v(n0)'))
    backwards=simulate(reverse)
    straight=simulate(make_netlist(LENGTH,WIRE_RADIUS,HEIGHT,N,START,STOP,30,PORT))
    if len(bent)!=len(straight): raise RuntimeError('Sweep sizes differ')
    err=0.; difference=0.; singular=0.; reciprocity=0.
    for (f,s11,s21),(_,s22,s12),(_,base11,base21) in zip(bent,backwards,straight):
        ref=reference(f,dl,dc)
        err=max(err,abs(s11-ref[0,0]),abs(s21-ref[1,0]))
        difference=max(difference,abs(s11-base11),abs(s21-base21))
        reciprocity=max(reciprocity,abs(s21-s12))
        smat=np.array([[s11,s12],[s21,s22]])
        singular=max(singular,float(np.linalg.svd(smat,compute_uv=False)[0]))
    print(f'{len(bent)} frequencies {START:g} to {STOP:g} Hz')
    print(f'Max complex S error vs distributed reference: {err:.6g}')
    print(f'Max complex difference vs equal-length straight: {difference:.6g}')
    print(f'Max sampled S-matrix singular value: {singular:.9g}')
    print(f'Max reciprocity difference |S21-S12|: {reciprocity:.6g}')
    print('Sampled-frequency passivity check only; not a broadband proof.')
    if err>1e-4 or singular>1.0000001 or reciprocity>1e-6: raise SystemExit('Check failed')


if __name__ == '__main__': main()
