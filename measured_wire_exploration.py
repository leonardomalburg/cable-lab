"""Exploratory comparison to a published insulated-wire measurement.

Hollaus et al. (2022), COMPEL, doi:10.1108/COMPEL-03-2021-0098,
Table 1: a 1 m black PVC-insulated wire on a copper ground plane at 59.46 MHz.
This deliberately compares an air-only model with an insulated wire to show
model mismatch. It is not validation and does not model the measurement fixture.
"""
import math
from cable import parameters, EPS0, MU0

length=1.0
radius=math.sqrt(1.5e-6/math.pi) # equivalent radius of 1.5 mm^2 conductor
height=.003/2  # estimate: centered conductor, insulation touching plane
r,l,c=parameters(length,radius,height)
vp=1/math.sqrt(l*c)
observed={'R (ohm/m)':1.325222,'L (nH/m)':293.0912,'C (pF/m)':68.92185,'Velocity (m/s)':2.224949e8}
predicted={'R (ohm/m)':r,'L (nH/m)':l*1e9,'C (pF/m)':c*1e12,'Velocity (m/s)':vp}
print('1 m PVC-insulated wire: air-only model comparison, not validation')
for key in observed:
 print(f'{key}: model {predicted[key]:.6g}; reported {observed[key]:.6g}; relative difference {(predicted[key]/observed[key]-1)*100:.1f}%')
print('Model omits insulation, skin effect, finite ground plane and fixture.')
