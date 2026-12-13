"""Experimental passive redistribution of one bend's correction; not in the app.

This smears the total negative correction uniformly over a chosen 0.2 m region.
The width is an engineering assumption, not a result established by Lam's
circuit. All resulting per-cell L and C must be positive. Frequency response
must be compared with the reference and the approximation independently tested.
"""
import math
from cable import parameters, make_netlist, simulate
from bend_circuit_research import LENGTH, WIRE_RADIUS, HEIGHT, START, STOP, PORT, ladder_with_bend

DL=-1.636672e-9
DC=-77.846489e-15
WIDTH=.2


def distributed_netlist(n):
    if n < 2: raise ValueError('Need at least two cells')
    r,l,c=parameters(LENGTH,WIRE_RADIUS,HEIGHT)
    dx=LENGTH/n; start=(LENGTH-WIDTH)/2; end=start+WIDTH
    lines=['* Experimental positive-element spread-bend approximation',
           f'Vsrc src 0 AC 2',f'Rsrc src n0 {PORT}',f'Rload n{n} 0 {PORT}']
    total_l=total_c=0.
    for i in range(n):
        overlap=max(0.,min((i+1)*dx,end)-max(i*dx,start))
        cell_l=l*dx+DL*overlap/WIDTH
        cell_c=c*dx+DC*overlap/WIDTH
        if cell_l<=0 or cell_c<=0: raise ValueError('Nonpositive cell element')
        total_l+=cell_l-l*dx;total_c+=cell_c-c*dx
        lines += [f'Cleft{i} n{i} 0 {cell_c/2:.16g}',
                  f'Rwire{i} n{i} mid{i} {r*dx:.16g}',
                  f'Lwire{i} mid{i} n{i+1} {cell_l:.16g}',
                  f'Cright{i} n{i+1} 0 {cell_c/2:.16g}']
    if not math.isclose(total_l,DL,rel_tol=1e-10) or not math.isclose(total_c,DC,rel_tol=1e-10):
        raise ValueError('Correction not conserved')
    lines+=['.control','set noaskquit','set wr_singlescale','set wr_vecnames',
            f'ac dec 30 {START:.16g} {STOP:.16g}',
            'let s11 = v(n0)-1',f'let s21 = v(n{n})',
            'let s11re = real(s11)','let s11im = imag(s11)',
            'let s21re = real(s21)','let s21im = imag(s21)',
            'wrdata result.dat s11re s11im s21re s21im','quit','.endc','.end','']
    return '\n'.join(lines)


if __name__=='__main__':
    original=simulate(ladder_with_bend(DL,DC,160))
    spread=simulate(distributed_netlist(160))
    fine=simulate(distributed_netlist(320))
    if not len(original)==len(spread)==len(fine): raise RuntimeError('Sweep sizes differ')
    deviation=max(max(abs(a[1]-b[1]),abs(a[2]-b[2])) for a,b in zip(original,spread))
    refinement=max(max(abs(a[1]-b[1]),abs(a[2]-b[2])) for a,b in zip(spread,fine))
    print(f'Width = {WIDTH:g} m, total delta L = {DL*1e9:g} nH, delta C = {DC*1e15:g} fF')
    print(f'Max complex difference from lumped correction: {deviation:.6g}')
    print(f'Max complex difference between 160 and 320 cells: {refinement:.6g}')
    print('All R, L and C cells are positive; static passivity follows for this ladder.')
    print('Spread width is assumed; physical accuracy and broadband matching are unverified.')
