"""Double line integrals for thin horizontal wire segments (reduced kernel).

    N(p, q; c) = \\int_p \\int_q  ds dt / sqrt(|X(s) - Y(t)|^2 + c^2 + a^2)      [m]

p and q are straight horizontal segments given by 2-D end points (x, y); c is the
vertical offset between the planes that contain them (0 for wire-wire, 2h for
wire-image).  The wire radius a enters only through the reduced kernel, so the
effective vertical offset is ce = sqrt(c^2 + a^2) > 0 and every integrand is finite.

Three evaluation paths, all in float64:
  parallel / collinear  closed form (Grover / Paul parallel-filament formula)
  well separated        8 x 8 Gauss-Legendre product rule
  near, non-parallel    inner integral in closed form (asinh), outer integral by
                        composite 10-point Gauss-Legendre on panels graded
                        geometrically toward the points where the integrand is
                        steep (closest approach, projections, line intersection)
Accuracy targets and their tests are in tests/test_kernels.py.
"""
from __future__ import annotations
import numpy as np

_GL8 = np.polynomial.legendre.leggauss(8)
_GL10 = np.polynomial.legendre.leggauss(10)
PARALLEL_TOL = 1e-12        # |sin(angle)| below which segments count as parallel
FAR_FACTOR = 3.0            # "well separated": min distance >= FAR_FACTOR * longer length


def _g(u, d):
    return u * np.arcsinh(u / d) - np.sqrt(u * u + d * d)


def _seg_point_dist2(P, a0, a1):
    """Squared distances from points P (k,2) to segment a0-a1 (2-D)."""
    d = a1 - a0
    L2 = d @ d
    t = np.clip(((P - a0) @ d) / L2, 0.0, 1.0)
    Q = a0 + t[:, None] * d
    return ((P - Q) ** 2).sum(1)


def seg_seg_dist(p0, p1, q0, q1):
    """Minimum 2-D distance between two segments (0 if they intersect)."""
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    o1, o2 = orient(p0, p1, q0), orient(p0, p1, q1)
    o3, o4 = orient(q0, q1, p0), orient(q0, q1, p1)
    if o1 * o2 < 0 and o3 * o4 < 0:
        return 0.0
    d2 = min(_seg_point_dist2(np.array([q0, q1]), p0, p1).min(),
             _seg_point_dist2(np.array([p0, p1]), q0, q1).min())
    return float(np.sqrt(d2))


def _parallel(p0, p1, q0, q1, ce):
    u = (p1 - p0) / np.linalg.norm(p1 - p0)
    sq0, sq1 = (q0 - p0) @ u, (q1 - p0) @ u
    w = q0 - p0
    d = abs(w[0] * u[1] - w[1] * u[0])
    de = np.hypot(d, ce)
    a1, b1 = 0.0, np.linalg.norm(p1 - p0)
    a2, b2 = min(sq0, sq1), max(sq0, sq1)
    return _g(b1 - a2, de) + _g(a1 - b2, de) - _g(b1 - b2, de) - _g(a1 - a2, de)


def _far(p0, p1, q0, q1, ce):
    x, w = _GL8
    s = 0.5 * (x + 1.0)
    P = p0 + np.outer(s, p1 - p0)
    Q = q0 + np.outer(s, q1 - q0)
    R = np.sqrt(((P[:, None, :] - Q[None, :, :]) ** 2).sum(-1) + ce * ce)
    W = 0.25 * np.outer(w, w)
    return (W / R).sum() * np.linalg.norm(p1 - p0) * np.linalg.norm(q1 - q0)


def _inner(X, q0, v, Lq, ce):
    """\\int_0^Lq dt / sqrt(|X - q0 - t v|^2 + ce^2) for points X (k,2); closed form."""
    W = X - q0
    t0 = W @ v
    perp2 = (W * W).sum(1) - t0 * t0
    rho = np.sqrt(np.maximum(perp2, 0.0) + ce * ce)
    return np.arcsinh((Lq - t0) / rho) + np.arcsinh(t0 / rho)


def _graded_nodes(lo, hi, rlo, rhi, first=0.25, growth=2.0):
    """Panel boundaries on [lo, hi], graded toward both ends with first panel
    first*rlo (first*rhi) and geometric growth."""
    if hi - lo <= 0:
        return np.array([lo, hi])
    mid = 0.5 * (lo + hi)
    pts = [lo, hi]
    for start, r, sgn, lim in ((lo, rlo, 1, mid), (hi, rhi, -1, mid)):
        hstep = first * r
        x = start + sgn * hstep
        while (x < lim) if sgn > 0 else (x > lim):
            pts.append(x)
            hstep *= growth
            x += sgn * hstep
    return np.unique(np.array(pts))


def _near(p0, p1, q0, q1, ce):
    Lp, Lq = np.linalg.norm(p1 - p0), np.linalg.norm(q1 - q0)
    u, v = (p1 - p0) / Lp, (q1 - q0) / Lq
    # breakpoints on p where the integrand varies fastest
    bps = [0.0, Lp, (q0 - p0) @ u, (q1 - p0) @ u]
    cr = u[0] * v[1] - u[1] * v[0]
    if abs(cr) > PARALLEL_TOL:
        w = q0 - p0
        bps.append((w[0] * v[1] - w[1] * v[0]) / cr)       # line intersection
    ss = np.linspace(0, Lp, 65)
    dd = _seg_point_dist2(p0 + np.outer(ss, u), q0, q1)
    bps.append(ss[np.argmin(dd)])                         # coarse closest approach
    bps = np.unique(np.clip(bps, 0.0, Lp))
    rho = np.sqrt(_seg_point_dist2(p0 + np.outer(bps, u), q0, q1) + ce * ce)
    nodes = [bps[0]]
    for k in range(len(bps) - 1):
        nodes.extend(_graded_nodes(bps[k], bps[k + 1], rho[k], rho[k + 1])[1:])
    nodes = np.unique(np.array(nodes))
    x, w = _GL10
    a, b = nodes[:-1], nodes[1:]
    s = (0.5 * (b - a))[:, None] * (x[None, :] + 1.0) + a[:, None]
    ws = (0.5 * (b - a))[:, None] * w[None, :]
    X = p0 + np.outer(s.ravel(), u)
    return float((ws.ravel() * _inner(X, q0, v, Lq, ce)).sum())


def nint(p0, p1, q0, q1, c, a):
    """N(p, q; c) for horizontal segments p = p0->p1, q = q0->q1 (2-D points) [m]."""
    p0, p1, q0, q1 = (np.asarray(z, float)[:2] for z in (p0, p1, q0, q1))
    ce = np.hypot(c, a)
    Lp, Lq = np.linalg.norm(p1 - p0), np.linalg.norm(q1 - q0)
    u, v = (p1 - p0) / Lp, (q1 - q0) / Lq
    if abs(u[0] * v[1] - u[1] * v[0]) < PARALLEL_TOL:
        return _parallel(p0, p1, q0, q1, ce)
    dmin = seg_seg_dist(p0, p1, q0, q1)
    if dmin >= FAR_FACTOR * max(Lp, Lq):
        return _far(p0, p1, q0, q1, ce)
    # integrate along the longer segment's partner: outer on the shorter one is
    # cheaper and the result is symmetric, so pick outer = shorter segment
    if Lp <= Lq:
        return _near(p0, p1, q0, q1, ce)
    return _near(q0, q1, p0, p1, ce)
