"""Quasi-static PEEC for a horizontal thin wire above an ideal ground plane.

Unknowns: one uniform current per segment (N), one uniform line charge per
node-centred charge cell (M = N + 1 nodes; a cell = the halves of the adjacent
segments).  Ground plane by images: image at depth -h, horizontal image current
reversed, image charge negated.

    L_ij = mu0/4pi * (t_i . t_j) * [ N(i,j; 0) - N(i,j; 2h) ]                 [H]
    P_mn = [ sum_{p in m, q in n} N(p,q; 0) - N(p,q; 2h) ] / (4 pi eps0 l_m l_n)   [1/F]
    C    = P^-1                                                                  [F]
    A[k, from] = +1, A[k, to] = -1                                               [-]
    Y    = j w C + A^T (R + j w L)^-1 A                                          [S]

All double integrals are evaluated once on half-segments ("pieces"); segment
integrals (for L) and cell integrals (for P) are exact sums of piece integrals.
"""
from __future__ import annotations
import time
from dataclasses import dataclass
import numpy as np
from .kernels import nint
from .geometry import Mesh

MU0 = 4e-7 * np.pi
EPS0 = 8.8541878128e-12
C0 = 1.0 / np.sqrt(MU0 * EPS0)
SIGMA_CU = 5.8e7


def piece_matrices(m: Mesh):
    """Half-segment integral matrices Nr (wire-wire) and Ni (wire-image) [m],
    pieces ordered (seg0 first half, seg0 second half, seg1 first half, ...)."""
    P0 = m.nodes[m.segs[:, 0]]
    P1 = m.nodes[m.segs[:, 1]]
    mid = 0.5 * (P0 + P1)
    a_ = np.empty((2 * m.N, 2)); b_ = np.empty((2 * m.N, 2))
    a_[0::2], b_[0::2] = P0, mid
    a_[1::2], b_[1::2] = mid, P1
    K = 2 * m.N
    Nr = np.zeros((K, K)); Ni = np.zeros((K, K))
    for i in range(K):
        for j in range(i, K):
            Nr[i, j] = Nr[j, i] = nint(a_[i], b_[i], a_[j], b_[j], 0.0, m.a)
            Ni[i, j] = Ni[j, i] = nint(a_[i], b_[i], a_[j], b_[j], 2 * m.h, m.a)
    return Nr, Ni


@dataclass
class Model:
    mesh: Mesh
    L: np.ndarray      # [H]   (N,N)
    P: np.ndarray      # [1/F] (M,M)
    C: np.ndarray      # [F]   (M,M)
    A: np.ndarray      # [-]   (N,M)
    R: np.ndarray      # [Ohm] (N,)  series resistance per segment (DC copper by default)
    build_seconds: float = 0.0

    # ---------------- frequency domain ----------------
    def Ynodal(self, f):
        w = 2 * np.pi * f
        Zb = np.diag(self.R) + 1j * w * self.L
        return 1j * w * self.C + self.A.T @ np.linalg.solve(Zb, self.A)

    def Yport(self, f):
        Y = self.Ynodal(f)
        p = self.mesh.ports
        q = [i for i in range(self.mesh.M) if i not in p]
        return Y[np.ix_(p, p)] - Y[np.ix_(p, q)] @ np.linalg.solve(Y[np.ix_(q, q)], Y[np.ix_(q, p)])

    def S(self, freqs, z0=50.0):
        """Complex S-parameters (n_f, 2, 2), reference impedance z0 at both ports."""
        out = np.empty((len(freqs), 2, 2), complex)
        I = np.eye(2)
        for k, f in enumerate(freqs):
            Y = self.Yport(f)
            out[k] = (I - z0 * Y) @ np.linalg.inv(I + z0 * Y)
        return out

    # ---------------- time domain / checks ----------------
    def state_matrix(self, Cmat=None, z0=50.0):
        """d/dt [I; phi] = S [I; phi] with z0 terminations at both ports."""
        Cm = self.C if Cmat is None else Cmat
        G = np.zeros((self.mesh.M, self.mesh.M))
        for p in self.mesh.ports:
            G[p, p] = 1.0 / z0
        Li = np.linalg.inv(self.L)
        Ci = np.linalg.inv(Cm)
        return np.block([[-Li @ np.diag(self.R), Li @ self.A],
                         [-Ci @ self.A.T, -Ci @ G]])

    def checks(self, freqs, Cmat=None, z0=50.0):
        """Reciprocity, definiteness, passivity and stability of the full circuit."""
        Cm = self.C if Cmat is None else Cmat
        orig = self.C
        self.C = Cm
        try:
            rec, minre, maxs = 0.0, np.inf, 0.0
            for f in freqs:
                Y = self.Yport(f)
                rec = max(rec, np.abs(Y - Y.T).max() / np.abs(Y).max())
                minre = min(minre, np.linalg.eigvalsh(0.5 * (Y + Y.conj().T)).min() / np.abs(Y).max())
                Sm = (np.eye(2) - z0 * Y) @ np.linalg.inv(np.eye(2) + z0 * Y)
                maxs = max(maxs, np.linalg.svd(Sm, compute_uv=False).max())
            ev = np.linalg.eigvals(self.state_matrix(Cm, z0))
        finally:
            self.C = orig
        return dict(
            L_sym=float(np.abs(self.L - self.L.T).max() / np.abs(self.L).max()),
            L_eigmin_H=float(np.linalg.eigvalsh(self.L).min()),
            P_eigmin=float(np.linalg.eigvalsh(self.P).min()),
            C_eigmin_F=float(np.linalg.eigvalsh(0.5 * (Cm + Cm.T)).min()),
            C_negative_branches=int((np.triu(Cm, 1) > 0).sum()),
            reciprocity_relerr=float(rec),
            passivity_min_eig_ReY_rel=float(minre),
            max_singular_S=float(maxs),
            max_Re_lambda=float(ev.real.max()),
        )


def build_model(m: Mesh, sigma=SIGMA_CU, R=None) -> Model:
    t0 = time.time()
    Nr, Ni = piece_matrices(m)
    D = Nr - Ni
    # segment k = pieces 2k, 2k+1
    Sg = np.zeros((2 * m.N, m.N))
    Sg[np.arange(2 * m.N), np.repeat(np.arange(m.N), 2)] = 1.0
    t = m.nodes[m.segs[:, 1]] - m.nodes[m.segs[:, 0]]
    seglen = np.linalg.norm(t, axis=1)
    t = t / seglen[:, None]
    L = MU0 / (4 * np.pi) * (t @ t.T) * (Sg.T @ D @ Sg)
    # cell n = pieces adjacent to node n
    Sc = np.zeros((2 * m.N, m.M))
    for k, (i0, i1) in enumerate(m.segs):
        Sc[2 * k, i0] = 1.0
        Sc[2 * k + 1, i1] = 1.0
    plen = np.repeat(seglen / 2, 2)
    cl = Sc.T @ plen
    P = (Sc.T @ D @ Sc) / (4 * np.pi * EPS0 * np.outer(cl, cl))
    P = 0.5 * (P + P.T)
    L = 0.5 * (L + L.T)
    C = np.linalg.inv(P)
    C = 0.5 * (C + C.T)
    A = np.zeros((m.N, m.M))
    A[np.arange(m.N), m.segs[:, 0]] = 1.0
    A[np.arange(m.N), m.segs[:, 1]] = -1.0
    if R is None:
        R = seglen / (sigma * np.pi * m.a ** 2)
    return Model(m, L, P, C, A, np.asarray(R, float), time.time() - t0)


def tl_params(a, h):
    """Per-unit-length L', C' of a round wire over a perfect plane (air) [H/m, F/m]."""
    x = np.arccosh(h / a)
    return MU0 / (2 * np.pi) * x, 2 * np.pi * EPS0 / x
