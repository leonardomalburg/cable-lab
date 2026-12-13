"""Plot the sensitivity of the provisional bend correction width."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import bend_positive_research as spread
import bend_circuit_research as point
from cable import simulate

point.STOP=spread.STOP=1e9
n=640
reference=simulate(point.ladder_with_bend(spread.DL,spread.DC,n))
fig, ax=plt.subplots(figsize=(8,4.8))
for width in (.1,.2,.4):
    spread.WIDTH=width
    data=simulate(spread.distributed_netlist(n))
    f=[row[0] for row in data]
    error=[max(abs(a[1]-b[1]),abs(a[2]-b[2])) for a,b in zip(data,reference)]
    ax.semilogx(f,error,label=f'{width:g} m region')
ax.axvline(1e8,color='black',linestyle=':',linewidth=1,label='100 MHz')
ax.set_xlabel('Frequency (Hz)')
ax.set_ylabel('Max complex |ΔS11| or |ΔS21|')
ax.set_title('Sensitivity to assumed correction width\nComparison to experimental lumped circuit, not measurement',fontsize=10)
ax.grid(True,which='both',alpha=.3);ax.legend(fontsize=8);fig.tight_layout()
out=Path('output/bend-width-sensitivity.png');out.parent.mkdir(exist_ok=True)
fig.savefig(out,dpi=150)
print(out.resolve())
