"""Cable Lab routes: straight blocks and circular bends in a horizontal plane at
height h above an ideal ground plane, meshed into straight segments.

Arcs are represented by inscribed chords (vertices on the true arc), never by a
Manhattan staircase.  Straight blocks are graded so that segment lengths change
by at most `grading` between neighbours, starting from the adjacent chord length.
"""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
from .kernels import seg_seg_dist


class GeometryError(ValueError):
    """Raised for physically invalid or unsupported wire geometry."""


@dataclass
class Straight:
    length: float                      # [m]


@dataclass
class Bend:
    radius: float                      # centreline radius [m]
    angle_deg: float = 90.0            # + = left turn (counter-clockwise), - = right


@dataclass
class MeshOptions:
    chords_per_90: int = 16            # chords per 90 degrees of arc
    dmax: float = 20e-3                # max straight segment length [m]
    grading: float = 1.5               # max length ratio of neighbouring segments
    min_seg_over_a: float = 1.0        # reject segments shorter than this * a


@dataclass
class Mesh:
    nodes: np.ndarray                  # (M,2) node positions [m]
    segs: np.ndarray                   # (N,2) node indices, current from -> to
    block: np.ndarray                  # (N,) block index of each segment
    a: float                           # wire radius [m]
    h: float                           # wire axis height [m]
    ports: list = field(default_factory=list)

    @property
    def N(self):
        return len(self.segs)

    @property
    def M(self):
        return len(self.nodes)

    def seglen(self):
        return np.linalg.norm(self.nodes[self.segs[:, 1]] - self.nodes[self.segs[:, 0]], axis=1)


def _graded_split(L, h_start, h_end, dmax, ratio):
    """Split length L into pieces that start near h_start, end near h_end, never exceed
    dmax, and change by at most `ratio` between neighbours.  Returns lengths."""
    if L <= 0:
        raise GeometryError("straight block length must be positive")
    hs = min(h_start or dmax, dmax)
    he = min(h_end or dmax, dmax)
    left, right = [], []
    a, b = hs, he
    rem = L
    while True:
        # grow from both ends until the middle can be filled with pieces <= current size
        cur = max(a, b)
        n_mid = int(np.ceil(rem / min(cur * ratio, dmax) - 1e-9))
        if rem <= a + b or n_mid <= 2 or (a >= dmax and b >= dmax):
            break
        left.append(a)
        right.append(b)
        rem -= a + b
        a, b = min(a * ratio, dmax), min(b * ratio, dmax)
    n_mid = max(1, int(np.ceil(rem / min(max(a, b) * ratio, dmax) - 1e-9)))
    mid = [rem / n_mid] * n_mid
    pieces = left + mid + right[::-1]
    return np.array(pieces)


def build_route(blocks, a, h, opts: MeshOptions = MeshOptions(), start=(0.0, 0.0), heading_deg=0.0):
    """Mesh a route.  Ports are at the two route ends (ideal zero-length connection
    to the plane).  Validates the geometry and raises GeometryError if invalid."""
    if a <= 0 or h <= 0:
        raise GeometryError("wire radius and height must be positive")
    if h <= a:
        raise GeometryError(f"wire axis height h={h} m must exceed radius a={a} m (wire would touch the plane)")
    if not blocks:
        raise GeometryError("empty route")
    for k, b in enumerate(blocks):
        if isinstance(b, Bend):
            if b.radius <= a:
                raise GeometryError(f"block {k}: bend radius {b.radius} m <= wire radius {a} m (inner side self-intersects)")
            if not (0 < abs(b.angle_deg) <= 180):
                raise GeometryError(f"block {k}: bend angle must be in (0, 180] degrees")
        elif isinstance(b, Straight):
            if b.length <= 0:
                raise GeometryError(f"block {k}: straight length must be positive")
        else:
            raise GeometryError(f"block {k}: unknown block type {type(b).__name__}")

    # ---- chord lengths of bends (needed to grade adjacent straights) ----
    def nchords(b):
        return max(1, int(round(opts.chords_per_90 * abs(b.angle_deg) / 90.0)))

    def chord(b):
        n = nchords(b)
        return 2 * b.radius * np.sin(np.deg2rad(abs(b.angle_deg)) / n / 2)

    pos = np.array(start, float)
    hd = np.deg2rad(heading_deg)
    nodes = [pos.copy()]
    segs, blk = [], []
    for k, b in enumerate(blocks):
        d = np.array([np.cos(hd), np.sin(hd)])
        if isinstance(b, Straight):
            hs = chord(blocks[k - 1]) if k > 0 and isinstance(blocks[k - 1], Bend) else None
            he = chord(blocks[k + 1]) if k + 1 < len(blocks) and isinstance(blocks[k + 1], Bend) else None
            for L in _graded_split(b.length, hs, he, opts.dmax, opts.grading):
                pos = pos + L * d
                nodes.append(pos.copy())
                segs.append((len(nodes) - 2, len(nodes) - 1))
                blk.append(k)
        else:
            n = nchords(b)
            sgn = np.sign(b.angle_deg)
            nrm = sgn * np.array([-d[1], d[0]])           # towards the centre
            centre = pos + b.radius * nrm
            phi0 = np.arctan2(pos[1] - centre[1], pos[0] - centre[0])
            dphi = np.deg2rad(b.angle_deg)
            for j in range(1, n + 1):
                phi = phi0 + dphi * j / n
                p = centre + b.radius * np.array([np.cos(phi), np.sin(phi)])
                nodes.append(p)
                segs.append((len(nodes) - 2, len(nodes) - 1))
                blk.append(k)
            pos = nodes[-1].copy()
            hd += dphi
    m = Mesh(np.array(nodes), np.array(segs), np.array(blk), a, h, ports=[0, len(nodes) - 1])
    validate_mesh(m, opts)
    return m


def validate_mesh(m: Mesh, opts: MeshOptions = MeshOptions()):
    """Reject meshes that are physically invalid or outside the thin-wire model."""
    L = m.seglen()
    if L.min() < opts.min_seg_over_a * m.a * (1 - 1e-9):
        raise GeometryError(
            f"segment of {L.min()*1e3:.3f} mm is shorter than {opts.min_seg_over_a} x wire radius "
            f"({m.a*1e3:.3f} mm): thin-wire reduced kernel not valid; use fewer chords or set "
            f"MeshOptions.min_seg_over_a lower for a numerical study")
    # clearance: parts of the wire that are far apart along the path must not come
    # closer than 2a (surfaces touching) anywhere in plan view
    cum = np.r_[0, np.cumsum(L)]
    P = m.nodes
    for i in range(m.N):
        for j in range(i + 2, m.N):
            path_gap = cum[j] - cum[i + 1]            # wire length strictly between them
            if path_gap < np.pi * m.a:
                continue                            # neighbours along the wire itself
            d = seg_seg_dist(P[m.segs[i, 0]], P[m.segs[i, 1]], P[m.segs[j, 0]], P[m.segs[j, 1]])
            if d < 2 * m.a:
                raise GeometryError(
                    f"segments {i} and {j} come {d*1e3:.3f} mm apart (< 2a = {2*m.a*1e3:.3f} mm): "
                    "wire overlaps or touches itself")
    return True
