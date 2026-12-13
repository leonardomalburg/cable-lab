"""Compare analytical straight-line models; does not run ngspice."""
import csv
import math
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from cable import COPPER_RESISTIVITY, MU0, parameters, line_s
from skin_effect import internal_impedance, line_s_with_skin

radius=.001;height=.02
frequency=np.logspace(5,8,121)
imp=[internal_impedance(float(f),radius) for f in frequency]
rdc=parameters(1,radius,height)[0]
fig,axs=plt.subplots(3,1,figsize=(8,8),sharex=True)
axs[0].loglog(frequency,[z.real for z in imp],label='AC resistance')
axs[0].axhline(rdc,color='tab:orange',linestyle='--',label='DC resistance')
axs[0].set_ylabel("Resistance (Ω/m)")
axs[1].semilogx(frequency,[z.imag/(2*math.pi*f)*1e9 for z,f in zip(imp,frequency)],label='Internal inductance')
axs[1].axhline(MU0/(8*math.pi)*1e9,color='tab:orange',linestyle='--',label='Low-frequency limit')
axs[1].set_ylabel("Internal L (nH/m)")
rows=[]
for length in (1,10):
 r,l,c=parameters(length,radius,height)
 diffs=[]
 for f in frequency:
  old=line_s(float(f),length,r,l,c)[1]
  new=line_s_with_skin(float(f),length,radius,height)[1]
  diffs.append(20*math.log10(abs(new))-20*math.log10(abs(old)))
 axs[2].semilogx(frequency,diffs,label=f'{length} m wire')
 if length==1: rows=diffs
axs[2].axhline(0,color='black',linewidth=.5)
axs[2].set_ylabel('Change in |S21| (dB)')
axs[2].set_xlabel('Frequency (Hz)')
for ax in axs:ax.grid(True,which='both',alpha=.3);ax.legend(fontsize=8)
fig.suptitle('Skin-effect analytical reference · copper wire above ideal ground\n1 mm radius, 20 mm centre height, 50 Ω ports; no plane proximity loss',fontsize=10)
fig.tight_layout()
out=Path('output');out.mkdir(exist_ok=True)
fig.savefig(out/'skin-effect-comparison.png',dpi=150)
with (out/'skin-effect-data.csv').open('w',newline='') as fp:
 writer=csv.writer(fp);writer.writerow(['frequency_hz','ac_resistance_ohm_per_m','internal_inductance_h_per_m','s21_difference_1m_db'])
 for f,z,d in zip(frequency,imp,rows):writer.writerow([f,z.real,z.imag/(2*math.pi*f),d])
for f in (1e5,1e6,1e8):
 z=internal_impedance(f,radius)
 print(f'{f:g} Hz: R={z.real:.6g} ohm/m; Lint={z.imag/(2*math.pi*f)*1e9:.6g} nH/m')
print('Saved comparison plot and data in output/')
