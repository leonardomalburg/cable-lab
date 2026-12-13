"""Circuit realization of a Model, shared by the SPICE netlist and the LTspice
schematic writers (single source of truth: the element list).

Capacitance-network variants (the inductive part is identical in all three):
  "exact"       C = P^-1 realized exactly: node-to-plane capacitors (row sums of C)
                plus node-to-node capacitors of value -C_ij.  Some of the latter are
                NEGATIVE (second-neighbour discretization artifact).
  "controlled"  Exact, with positive capacitors only: each negative node-to-node
                capacitor -x (x > 0) between nodes i, j is replaced by
                  E_k  u_k 0  i j 1          (u_k = V(i) - V(j))
                  CX_k u_k w_k  x            (positive capacitor)
                  VS_k w_k 0  0              (senses I = j w x (V(i) - V(j)))
                  FI_k i 0 VS_k -1 ;  FJ_k j 0 VS_k 1
                which injects exactly the current of a capacitor -x between i and j.
  "omitneg"     APPROXIMATION: the negative node-to-node capacitors are left out;
                all other elements unchanged.  Equivalent to C' = C + sum x (e_i-e_j)(e_i-e_j)^T,
                which is still positive definite (so the circuit stays passive), but
                is not the model's matrix.  Its effect on S is reported, never hidden.
Test bench (all variants): V1 s 0 AC 2, RS s p1 50, RL p2 0 50  ->  S11 = V(p1) - 1,
S21 = V(p2) (both ports referenced to 50 ohm, plane = node 0).
"""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np

VARIANTS = ("exact", "controlled", "omitneg")


@dataclass
class Element:
    kind: str          # V R L C K E F
    name: str
    nodes: tuple       # node names (K: inductor names)
    value: str         # SPICE value text


@dataclass
class Circuit:
    elements: list = field(default_factory=list)
    variant: str = "exact"
    C_realized: np.ndarray = None      # node capacitance matrix the circuit implements [F]
    meta: dict = field(default_factory=dict)

    def count(self):
        out = {}
        for e in self.elements:
            out[e.kind] = out.get(e.kind, 0) + 1
        return out


def eng(x):
    """SPICE engineering notation for frequencies (100k, 1Meg, ...)."""
    for div, suf in ((1e9, "G"), (1e6, "Meg"), (1e3, "k")):
        if abs(x) >= div:
            return f"{x/div:g}{suf}"
    return f"{x:g}"


def fmt(x):
    return f"{x:.12e}"


def node_name(model, i):
    p = model.mesh.ports
    return "p1" if i == p[0] else ("p2" if i == p[1] else f"n{i}")


def build_circuit(model, variant="exact", z0=50.0, vac=2.0):
    if variant not in VARIANTS:
        raise ValueError(f"variant must be one of {VARIANTS}")
    m = model.mesh
    nn = lambda i: node_name(model, i)
    el = [Element("V", "V1", ("s", "0"), f"AC {vac:g} 0"),
          Element("R", "RS", ("s", "p1"), f"{z0:g}"),
          Element("R", "RL", ("p2", "0"), f"{z0:g}")]
    # series branches: L_k from node 'from' to x_k, R_k from x_k to node 'to'
    for k, (i0, i1) in enumerate(m.segs):
        el.append(Element("L", f"L{k}", (nn(i0), f"x{k}"), fmt(model.L[k, k])))
        el.append(Element("R", f"R{k}", (f"x{k}", nn(i1)), fmt(model.R[k])))
    # magnetic couplings
    Ld = np.diag(model.L)
    for i in range(m.N):
        for j in range(i + 1, m.N):
            k = model.L[i, j] / np.sqrt(Ld[i] * Ld[j])
            if k != 0.0:
                if abs(k) >= 1:
                    raise ValueError(f"|k| >= 1 between L{i}, L{j}: L matrix not positive definite")
                el.append(Element("K", f"K{i}_{j}", (f"L{i}", f"L{j}"), f"{k:.12f}"))
    # electric network
    C = model.C
    Creal = C.copy()
    rs = C.sum(1)
    if (rs <= 0).any():
        raise ValueError("a node-to-plane capacitance (row sum of C) is not positive")
    for i in range(m.M):
        el.append(Element("C", f"CG{i}", (nn(i), "0"), fmt(rs[i])))
    nneg = 0
    for i in range(m.M):
        for j in range(i + 1, m.M):
            cb = -C[i, j]                           # branch capacitance between i and j
            if cb == 0.0:
                continue
            if cb > 0 or variant == "exact":
                el.append(Element("C", f"CM{i}_{j}", (nn(i), nn(j)), fmt(cb)))
                nneg += cb < 0
            elif variant == "controlled":
                x = -cb
                el.append(Element("E", f"E{i}_{j}", (f"u{i}_{j}", "0", nn(i), nn(j)), "1"))
                el.append(Element("C", f"CX{i}_{j}", (f"u{i}_{j}", f"w{i}_{j}"), fmt(x)))
                el.append(Element("V", f"VS{i}_{j}", (f"w{i}_{j}", "0"), "0"))
                el.append(Element("F", f"FI{i}_{j}", (nn(i), "0", f"VS{i}_{j}"), "-1"))
                el.append(Element("F", f"FJ{i}_{j}", (nn(j), "0", f"VS{i}_{j}"), "1"))
                nneg += 1
            else:                                   # omitneg: leave the branch -x out,
                x = C[i, j]                         # which adds x (e_i - e_j)(e_i - e_j)^T to C
                Creal[i, j] -= x
                Creal[j, i] -= x
                Creal[i, i] += x
                Creal[j, j] += x
                nneg += 1
    return Circuit(el, variant, Creal, dict(N=m.N, M=m.M, negative_branches=nneg, z0=z0, vac=vac))


# ---------------------------------------------------------------- netlist
def to_netlist(circ: Circuit, title="Cable Lab PEEC circuit", ac=(20, 1e5, 1e8), outfile=None,
               dialect="ngspice", tran=None):
    """AC netlist (default) or, with tran=(tstep, tstop), a transient netlist in which
    V1 is a 0 -> 2 V step with 0.2 ns rise (incident wave 1 V)."""
    lines = [f"* {title}", f"* variant = {circ.variant}; N = {circ.meta['N']} segments, M = {circ.meta['M']} nodes"]
    for e in circ.elements:
        if e.name == "V1" and tran is not None:
            lines.append(f"V1 s 0 PWL(0 0 0.2n {circ.meta['vac']:g})")
        elif e.kind == "L":
            extra = " Rser=0" if dialect == "ltspice" else ""
            lines.append(f"{e.name} {' '.join(e.nodes)} {e.value}{extra}")
        else:
            lines.append(f"{e.name} {' '.join(e.nodes)} {e.value}")
    if tran is None:
        lines.append(f".ac dec {ac[0]} {eng(ac[1])} {eng(ac[2])}")
    else:
        lines.append(f".tran {tran[0]:g} {tran[1]:g} 0 {tran[0]:g}")
    if dialect == "ngspice" and outfile:
        lines += [".control", "run", f"wrdata {outfile} v(p1) v(p2)", ".endc"]
    lines.append(".end")
    return "\n".join(lines) + "\n"


def realized_model(model, circ: Circuit):
    """Copy of the model whose C matrix is the one the circuit implements."""
    import copy
    M2 = copy.copy(model)
    M2.C = circ.C_realized
    return M2
