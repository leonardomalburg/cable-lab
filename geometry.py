"""Connected straight and quarter-circle blocks on a horizontal construction grid.

Coordinates are physical metres. Rendering can use a separate, compressed scale.
This module describes geometry only; it does not calculate the electrical effect
of bends or interactions between distant parts of a route.
"""

from __future__ import annotations

from math import cos, isfinite, pi, sin

GRID_M = 0.01


def build_route(blocks, height_m):
    if not isfinite(height_m) or height_m <= 0:
        raise ValueError('Height must be finite and positive.')
    if not blocks:
        raise ValueError('Add at least one block.')
    x = y = heading = length = 0.0
    result = []
    for block in blocks:
        kind = block.get('type')
        units = block.get('grid_units')
        if isinstance(units, bool) or not isinstance(units, int) or units < 1:
            raise ValueError('Each block needs a positive whole number of grid units.')
        d = units * GRID_M
        start = (x, y, height_m)
        if kind == 'straight':
            x += d * cos(heading)
            y += d * sin(heading)
            block_length = d
        elif kind == 'bend':
            turn = block.get('turn')
            if turn not in ('left', 'right'):
                raise ValueError('A bend must turn left or right.')
            sign = 1 if turn == 'left' else -1
            x += d * (cos(heading) - sign * sin(heading))
            y += d * (sin(heading) + sign * cos(heading))
            heading += sign * pi / 2
            block_length = d * pi / 2
        else:
            raise ValueError('Unknown block type.')
        length += block_length
        result.append({'type': kind, 'start_m': start, 'end_m': (x, y, height_m),
                       'length_m': block_length, 'heading_out_rad': heading})
    return {'blocks': result, 'total_length_m': length, 'height_m': height_m}
