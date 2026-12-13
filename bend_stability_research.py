"""Check stability of the provisional bend ladder using MNA poles.

The 80-section example matches bend_circuit_research.py. A positive-real-part
pole implies instability even when sampled frequency responses look passive.
This calculation does not validate the underlying physical bend model.
"""
import numpy as np
import scipy.linalg as la
from cable import parameters
from bend_circuit_research import LENGTH, WIRE_RADIUS, HEIGHT


def poles(sections=80, delta_l=-1.636672e-9, delta_c=-77.846489e-15):
    n=sections
    if n < 2 or n%2: raise ValueError('Use a positive even section count')
    r,l,c=parameters(LENGTH,WIRE_RADIUS,HEIGHT)
    nodes=n+3
    cap=np.zeros(nodes)
    cap[:n+1]=c*LENGTH/n
    cap[0]/=2;cap[n]/=2
    cap[n+2]=delta_c
    edges=[]
    for i in range(n):
        edges.append((i,n+1 if i==n//2-1 else i+1,l*LENGTH/n,r*LENGTH/n))
    edges.extend([(n+1,n+2,delta_l/2,0),(n+2,n//2,delta_l/2,0)])
    incidence=np.zeros((nodes,len(edges)))
    inductance=[];resistance=[]
    for j,(a,b,lv,rv) in enumerate(edges):
        incidence[a,j]=1;incidence[b,j]=-1
        inductance.append(lv);resistance.append(rv)
    conductance=np.zeros((nodes,nodes))
    conductance[0,0]=conductance[n,n]=1/50
    e=la.block_diag(np.diag(cap),np.diag(inductance))
    a=np.block([[-conductance,-incidence],[incidence.T,-np.diag(resistance)]])
    values=la.eigvals(a,e)
    return values[np.isfinite(values)]


if __name__ == '__main__':
    values=poles()
    unstable=values[values.real>1e6]
    print('Finite poles:',len(values),'clearly unstable poles:',len(unstable))
    for p in unstable:
        print(f'pole = {p.real:.6g} {p.imag:+.6g}j rad/s; oscillation {abs(p.imag)/(2*np.pi):.6g} Hz')
    if len(unstable)==0: raise SystemExit('Expected test result not reproduced')
