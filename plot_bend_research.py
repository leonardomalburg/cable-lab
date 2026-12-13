"""Plot the provisional bend experiment alongside an equal-length straight line."""
import math
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import bend_circuit_research as x
from cable import MU0, EPS0, make_netlist, simulate

l=x.calc(2,200,n=800)*MU0*x.HEIGHT
c=x.lam_capacitance_ratio(2,math.pi/2)*8*math.pi*EPS0*x.HEIGHT
bend=simulate(x.ladder_with_bend(l,c))
base=simulate(make_netlist(x.LENGTH,x.WIRE_RADIUS,x.HEIGHT,x.N,x.START,x.STOP,30,x.PORT))
f=[v[0] for v in bend]
db=lambda z: 20*math.log10(max(abs(z),1e-15))
fig,axs=plt.subplots(3,1,figsize=(8,8),sharex=True)
for i,label in [(1,'S11'),(2,'S21')]:
 ax=axs[i-1]
 ax.semilogx(f,[db(v[i]) for v in base],label='Straight, same length')
 ax.semilogx(f,[db(v[i]) for v in bend], '--',label='90° bend (experimental)')
 ax.set_ylabel(label+' magnitude (dB)');ax.grid(True,which='both',alpha=.3);ax.legend(fontsize=8)
for i,label in [(1,'S11'),(2,'S21')]:
 axs[2].semilogx(f,[db(v[i])-db(w[i]) for v,w in zip(bend,base)], label=label)
axs[2].axhline(0,color='black',linewidth=.5)
axs[2].set_ylabel('Bend − straight (dB)');axs[2].grid(True,which='both',alpha=.3);axs[2].legend(fontsize=8)
axs[-1].set_xlabel('Frequency (Hz)')
fig.suptitle('Wire above an ideal ground plane\nExperimental model; not validated against measurement',fontsize=11)
fig.tight_layout()
out=Path('output/bend-comparison.png');out.parent.mkdir(exist_ok=True)
fig.savefig(out,dpi=150)
print(out.resolve())
