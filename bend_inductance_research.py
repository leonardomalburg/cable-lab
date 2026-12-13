"""Finite-wire research check for a two-wire bend, not used by Cable Lab.

Uses a regularized Neumann integral and compares a bent wire with a straight
wire of equal length. Normalization is L/(2*mu0*b), with b=1 and a/b=0.1.
Finite straight lengths approximate, but do not reproduce, Lam's infinite line.
Requires NumPy. Do not treat this as a validated bend model.
"""
import numpy as np
from numpy.polynomial.legendre import leggauss
from math import pi

def calc(R,T,n=250):
    a=.1; d=1.9; angle=pi/2
    def nodes(length):
      x,w=leggauss(n);return (x+1)*length/2,w*length/2
    p,w=nodes(T);theta,wa=nodes(angle);phi=theta
    x=np.concatenate([-T+p,R*np.sin(phi),R+np.zeros(n)])
    y=np.concatenate([np.zeros(n),R*(1-np.cos(phi)),R+p])
    tx=np.concatenate([np.ones(n),np.cos(phi),np.zeros(n)])
    ty=np.concatenate([np.zeros(n),np.sin(phi),np.ones(n)])
    weights=np.concatenate([w,wa*R,w])
    xs=np.concatenate([p,T+R*theta,T+R*angle+p])
    def compute(x,y,tx,ty):
      ds=(x[:,None]-x[None,:])**2+(y[:,None]-y[None,:])**2
      kernel=(1/np.sqrt(ds+a*a)-1/np.sqrt(ds+d*d))
      return np.sum(weights[:,None]*weights[None,:]*(tx[:,None]*tx[None,:]+ty[:,None]*ty[None,:])*kernel)
    curved=compute(x,y,tx,ty)
    straight=compute(xs,np.zeros_like(xs),np.ones_like(xs),np.zeros_like(xs))
    return (curved-straight)/(4*pi)

if __name__ == '__main__':
    for r in (0.01, 2, 4):
        for lead, n in ((100, 400), (100, 800), (200, 800)):
            print(f'R/b={r:g}, straight length/b={lead}, points={n}: '
                  f'L/(2*mu0*b)={calc(r, lead, n):.8f}', flush=True)
