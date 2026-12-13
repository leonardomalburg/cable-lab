"""Experimental rounded-route PEEC simulation and LTspice export."""
import math
import tempfile
from pathlib import Path

import numpy as np
from cablelab_peec.geometry import Straight, Bend, MeshOptions, build_route
from cablelab_peec.model import build_model
from cablelab_peec.circuit import build_circuit, to_netlist
from cablelab_peec.asc import write_asc
from cablelab_peec.spice_run import run_ngspice_S


def simulate_route(req):
    raw = req['blocks']
    if not isinstance(raw, list) or not 1 <= len(raw) <= 12:
        raise ValueError('Use between 1 and 12 blocks for the PEEC model.')
    radius = float(req['diameter_mm']) / 2000
    height = float(req['height_mm']) / 1000
    start, stop = float(req['start_hz']), float(req['stop_hz'])
    if not all(math.isfinite(x) for x in (radius, height, start, stop)):
        raise ValueError('All dimensions and frequencies must be finite.')
    if not (radius > 0 and height > radius and 1 <= start < stop <= 1e8):
        raise ValueError('Check diameter and height; PEEC supports sweeps up to 100 MHz.')
    blocks, length, bend_radii = [], 0.0, []
    for item in raw:
        size = float(item['size'])
        if not math.isfinite(size) or not 0.01 <= size <= 1000:
            raise ValueError('Block dimensions must be between 0.01 and 1000 m.')
        if item['type'] == 'straight':
            blocks.append(Straight(size)); length += size
        elif item['type'] == 'bend' and item.get('turn') in ('left', 'right'):
            blocks.append(Bend(size, 90 if item['turn'] == 'left' else -90))
            length += math.pi * size / 2
            bend_radii.append(size)
        else:
            raise ValueError('Unknown block type or bend direction.')
    if not bend_radii:
        raise ValueError('Use the straight-wire simulation for a route without bends.')
    # Keep the exploratory dense matrix model responsive; disclose mesh resolution.
    chords = min(8, int(math.floor(min(bend_radii) * math.pi / (2 * radius))))
    if chords < 2:
        raise ValueError('Bend radius is too small relative to conductor radius.')
    opts = MeshOptions(chords_per_90=chords, dmax=max(length / 24, radius * 2))
    mesh = build_route(blocks, radius, height, opts)
    if mesh.N > 80:
        raise ValueError(f'This route requires {mesh.N} PEEC segments; the preview limit is 80. Simplify the route.')
    model = build_model(mesh)
    if np.linalg.eigvalsh(model.L).min() <= 0 or np.linalg.eigvalsh(model.C).min() <= 0:
        raise ValueError('The PEEC matrices are not positive definite for this geometry.')
    circ = build_circuit(model, variant='controlled')
    sweep = (30, start, stop)
    ng = to_netlist(circ, ac=sweep, outfile='out.txt', dialect='ngspice')
    with tempfile.TemporaryDirectory(prefix='cable_bend_') as temp:
        f, s11, s21 = run_ngspice_S(ng, workdir=temp, timeout=180)
        asc_path = Path(temp) / 'bend.asc'
        write_asc(circ, str(asc_path), ac=sweep)
        schematic = asc_path.read_text(encoding='utf-8')
    rows = [{'f': float(x), 's11': [float(a.real), float(a.imag)],
             's21': [float(b.real), float(b.imag)]} for x, a, b in zip(f, s11, s21)]
    return {'rows': rows, 'netlist': to_netlist(circ, ac=sweep, dialect='ltspice'),
            'schematic': schematic, 'sections': mesh.N, 'chords': chords,
            'length_m': length, 'negative_branches': int(circ.meta['negative_branches']),
            'model': 'peec'}
