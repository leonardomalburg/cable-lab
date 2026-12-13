"""Sensitivity of the positive-element spread model, research only.

The 0.1/0.2/0.4 m widths represent 10h/20h/40h for h=0.01 m.
High-frequency results are numerical sensitivity demonstrations, not validated
predictions: the quasistatic bend approximation can break down.
"""
import bend_positive_research as spread
import bend_circuit_research as point
from cable import simulate


def compare(stop_hz, cells=320):
    spread.STOP=point.STOP=stop_hz
    central=simulate(point.ladder_with_bend(spread.DL,spread.DC,cells))
    outputs=[]
    for width in (.1,.2,.4):
        spread.WIDTH=width
        coarse=simulate(spread.distributed_netlist(cells))
        fine=simulate(spread.distributed_netlist(cells*2))
        if not len(central)==len(coarse)==len(fine): raise ValueError('Sweep sizes differ')
        diff=max(max(abs(x[1]-y[1]),abs(x[2]-y[2])) for x,y in zip(coarse,central))
        refinement=max(max(abs(x[1]-y[1]),abs(x[2]-y[2])) for x,y in zip(coarse,fine))
        outputs.append((width,diff,refinement))
    return outputs


if __name__=='__main__':
    for stop in (1e8,5e8,1e9):
        print(f'\nStop frequency {stop/1e6:g} MHz; 320 vs 640 cells')
        for width,diff,refine in compare(stop):
            print(f'width={width:.1f} m; max difference from point={diff:.4g}; cell refinement={refine:.4g}')
    print('High-frequency numbers show numerical sensitivity, not physical validation.')
