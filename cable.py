"""Straight wire over an ideal plane: transmission-line reference and ngspice ladder."""

from __future__ import annotations

import argparse
import cmath
import csv
import math
import os
from pathlib import Path
import subprocess
import tempfile

MU0 = 4e-7 * math.pi
EPS0 = 8.8541878128e-12
COPPER_RESISTIVITY = 1.724e-8


def parameters(length, radius, height, resistivity=COPPER_RESISTIVITY):
    values = (length, radius, height, resistivity)
    if not all(math.isfinite(x) and x > 0 for x in values) or height <= radius:
        raise ValueError('Length, radius and resistivity must be positive; height must exceed radius.')
    shape = math.acosh(height / radius)
    return (resistivity / (math.pi * radius ** 2), MU0 * shape / (2 * math.pi),
            2 * math.pi * EPS0 / shape)


def line_s(frequency, length, r_per_m, l_per_m, c_per_m, port=50):
    """ABCD reference for a uniform RL-C line with equal real port references."""
    w = 2 * math.pi * frequency
    z = r_per_m + 1j * w * l_per_m
    y = 1j * w * c_per_m
    gamma = cmath.sqrt(z * y)
    zc = cmath.sqrt(z / y)
    gl = gamma * length
    a = cmath.cosh(gl)
    b = zc * cmath.sinh(gl)
    c = cmath.sinh(gl) / zc
    denominator = 2 * a + b / port + c * port
    return (b / port - c * port) / denominator, 2 / denominator


def make_netlist(length, radius, height, sections, f_start, f_stop, points, port=50):
    if not isinstance(sections, int) or sections < 1 or sections > 10000:
        raise ValueError('Sections must be an integer from 1 to 10000.')
    if not (0 < f_start < f_stop and points >= 2 and port > 0):
        raise ValueError('Invalid sweep or port impedance.')
    r, inductance, capacitance = parameters(length, radius, height)
    dx = length / sections
    lines = ['* Straight wire above ideal plane, symmetric pi sections',
             f'Vsrc src 0 AC 2', f'Rsrc src n0 {port:.16g}',
             f'Rload n{sections} 0 {port:.16g}']
    for i in range(sections):
        lines += [f'Cleft{i} n{i} 0 {capacitance * dx / 2:.16g}',
                  f'Rwire{i} n{i} mid{i} {r * dx:.16g}',
                  f'Lwire{i} mid{i} n{i+1} {inductance * dx:.16g}',
                  f'Cright{i} n{i+1} 0 {capacitance * dx / 2:.16g}']
    lines += ['.control', 'set noaskquit', 'set wr_singlescale', 'set wr_vecnames',
              f'ac dec {points} {f_start:.16g} {f_stop:.16g}',
              f'let s11 = v(n0)-1', f'let s21 = v(n{sections})',
              'let s11re = real(s11)', 'let s11im = imag(s11)',
              'let s21re = real(s21)', 'let s21im = imag(s21)',
              'wrdata result.dat s11re s11im s21re s21im', 'quit', '.endc', '.end', '']
    return '\n'.join(lines)


def make_ltspice_netlist(length, radius, height, sections, f_start, f_stop, points, port=50):
    """Complete AC test circuit with ordinary SPICE directives for LTspice."""
    ngspice_netlist = make_netlist(length, radius, height, sections, f_start, f_stop, points, port)
    circuit = ngspice_netlist.split('.control\n', 1)[0]
    notes = (f'* AC test setup: input source has 2 V AC amplitude and a {port:g} ohm reference.\n'
             f'* Output is terminated in {port:g} ohms.\n'
             f'* Plot S11 as V(n0)-1 and S21 as V(n{sections}); use dB() or phase().\n')
    return circuit + notes + f'.ac dec {points} {f_start:.16g} {f_stop:.16g}\n.end\n'


def make_ltspice_schematic(length, radius, height, sections, f_start, f_stop, points, port=50):
    """Draw the same uniform pi ladder using LTspice's built-in components.

    At internal nodes the two half-capacitors are combined into one capacitor.
    Named nets connect the end of one row to the start of the next row.
    """
    make_ltspice_netlist(length, radius, height, sections, f_start, f_stop, points, port)
    r, inductance, capacitance = parameters(length, radius, height)
    dx = length / sections
    per_row, x0, y0, cell, row_step = 8, 320, 64, 288, 240
    last_row = (sections - 1) // per_row
    last_col = (sections - 1) % per_row + 1
    last_x, last_y = x0 + cell * last_col, y0 + row_step * last_row
    lines = ['Version 4', f'SHEET 1 {x0+per_row*cell+400} {last_y+320}']
    wires, flags, symbols, text = [], [], [], []
    def wire(x1,y1,x2,y2):
        wires.append(f'WIRE {x1} {y1} {x2} {y2}')
    def flag(x,y,name):
        flags.append(f'FLAG {x} {y} {name}')
    def sym(kind,x,y,orientation,name,value,extra=()):
        symbols.extend([f'SYMBOL {kind} {x} {y} {orientation}', *extra,
                        f'SYMATTR InstName {name}', f'SYMATTR Value {value:.16g}'])
    def cap(x,y,name,value):
        wire(x,y+32,x,y)
        sym('cap',x-16,y+32,'R0',name,value)
        flag(x,y+96,'0')
    # Excitation: 2 V AC with 50-ohm source impedance.
    wire(32,y0,160,y0); wire(240,y0,x0,y0)
    symbols += [f'SYMBOL voltage 32 {y0-16} R0', 'SYMATTR InstName Vsrc',
                'SYMATTR Value 0', 'SYMATTR Value2 AC 2']
    flag(32,y0+80,'0')
    sym('res',256,y0-16,'R90','Rsrc',port,
        ['WINDOW 0 0 56 VBottom 2','WINDOW 3 32 56 VTop 2'])
    for i in range(sections):
        row, col = divmod(i, per_row)
        x,y = x0+cell*col, y0+row_step*row
        if col == 0:
            flag(x,y,f'n{i}')
            if row:
                text.append(f'TEXT {x} {y-64} Left 2 ;Continued from n{i}')
        cap(x,y,f'C{i}',capacitance*dx*(.5 if i==0 else 1))
        wire(x,y,x+16,y);wire(x+96,y,x+128,y);wire(x+208,y,x+cell,y)
        windows=['WINDOW 0 0 56 VBottom 2','WINDOW 3 32 56 VTop 2']
        sym('res',x+112,y-16,'R90',f'Rwire{i}',r*dx,windows)
        sym('ind',x+224,y-16,'R90',f'Lwire{i}',inductance*dx,windows)
        if col==per_row-1 and i+1<sections:
            flag(x+cell,y,f'n{i+1}')
    cap(last_x,last_y,f'C{sections}',capacitance*dx*.5)
    flag(last_x,last_y,f'n{sections}')
    wire(last_x+96,last_y,last_x,last_y);wire(last_x+96,last_y+16,last_x+96,last_y)
    sym('res',last_x+80,last_y,'R0','Rload',port)
    flag(last_x+96,last_y+96,'0')
    text.append(f'TEXT {x0} {last_y+160} Left 2 !.ac dec {points} {f_start:.16g} {f_stop:.16g}')
    text.append(f'TEXT {x0} {last_y+192} Left 2 ;S11 = V(n0)-1; S21 = V(n{sections}); 50 ohm reference')
    return '\n'.join(lines+wires+flags+symbols+text)+'\n'


def simulate(netlist, ngspice='ngspice'):
    with tempfile.TemporaryDirectory(prefix='cablelab_') as temp:
        root = Path(temp)
        (root / 'line.cir').write_text(netlist, encoding='ascii')
        run = subprocess.run([ngspice, '-b', 'line.cir'], cwd=root, text=True,
                             capture_output=True, timeout=60)
        output = root / 'result.dat'
        if run.returncode != 0 or not output.exists():
            raise RuntimeError(f'ngspice failed: {run.stdout}\n{run.stderr}')
        rows = []
        with output.open() as stream:
            next(stream)
            for line in stream:
                f, s11r, s11i, s21r, s21i = map(float, line.split())
                rows.append((f, complex(s11r, s11i), complex(s21r, s21i)))
        if not rows:
            raise RuntimeError('ngspice returned no data')
        return rows


def main():
    parser = argparse.ArgumentParser(description='Simulate a straight conductor above an ideal plane.')
    parser.add_argument('--length', type=float, default=1.0, help='length in metres')
    parser.add_argument('--radius', type=float, default=0.001, help='wire radius in metres')
    parser.add_argument('--height', type=float, default=0.02, help='centre height in metres')
    parser.add_argument('--sections', type=int, default=100)
    parser.add_argument('--start', type=float, default=1e5)
    parser.add_argument('--stop', type=float, default=1e8)
    parser.add_argument('--points', type=int, default=20, help='points per decade')
    parser.add_argument('--port', type=float, default=50.0)
    parser.add_argument('--ngspice', default=os.environ.get('NGSPICE', 'ngspice'))
    parser.add_argument('--output', type=Path, default=Path('output'))
    args = parser.parse_args()
    netlist = make_netlist(args.length, args.radius, args.height, args.sections, args.start,
                           args.stop, args.points, args.port)
    rows = simulate(netlist, args.ngspice)
    r, inductance, capacitance = parameters(args.length, args.radius, args.height)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'line.cir').write_text(netlist, encoding='ascii')
    with (args.output / 'response.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['frequency_hz', 's11_real', 's11_imag', 's21_real', 's21_imag',
                         'reference_s11_real', 'reference_s11_imag', 'reference_s21_real', 'reference_s21_imag'])
        for f, s11, s21 in rows:
            ref11, ref21 = line_s(f, args.length, r, inductance, capacitance, args.port)
            writer.writerow([f, s11.real, s11.imag, s21.real, s21.imag,
                             ref11.real, ref11.imag, ref21.real, ref21.imag])
    errors = [abs(s21 - line_s(f, args.length, r, inductance, capacitance, args.port)[1])
              for f, _, s21 in rows]
    print(f'R per m={r:.6g} ohm/m, L per m={inductance:.6g} H/m, C per m={capacitance:.6g} F/m')
    print(f'{len(rows)} frequencies; maximum absolute complex S21 error: {max(errors):.6g}')
    print(f'Wrote {args.output / "line.cir"} and {args.output / "response.csv"}')


if __name__ == '__main__':
    main()
