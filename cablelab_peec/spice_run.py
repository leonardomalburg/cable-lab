"""Run a netlist in ngspice (batch) and read S11 = V(p1) - 1, S21 = V(p2)."""
from __future__ import annotations
import os, subprocess, tempfile, shutil
import numpy as np


def ngspice_available():
    return shutil.which("ngspice") is not None


def run_ngspice_S(netlist_text, workdir=None, timeout=1800):
    """netlist_text must contain 'wrdata <file> v(p1) v(p2)' with the file name
    'out.txt' (relative).  Returns (f, S11, S21)."""
    wd = workdir or tempfile.mkdtemp(prefix="ngs_")
    cir = os.path.join(wd, "circuit.cir")
    with open(cir, "w", encoding="utf-8") as fh:
        fh.write(netlist_text)
    r = subprocess.run(["ngspice", "-b", "circuit.cir"], cwd=wd, capture_output=True, text=True, timeout=timeout)
    outp = os.path.join(wd, "out.txt")
    if r.returncode != 0 or not os.path.exists(outp):
        raise RuntimeError("ngspice failed:\n" + r.stdout[-3000:] + r.stderr[-3000:])
    d = np.loadtxt(outp)
    f = d[:, 0]
    v1 = d[:, 1] + 1j * d[:, 2]
    v2 = d[:, 4] + 1j * d[:, 5]
    return f, v1 - 1.0, v2


def run_ngspice_tran(netlist_text, workdir=None, timeout=3600):
    """Transient netlist with 'wrdata out.txt v(p1) v(p2)'.  Returns (t, v1, v2)."""
    wd = workdir or tempfile.mkdtemp(prefix="ngs_")
    open(os.path.join(wd, "circuit.cir"), "w").write(netlist_text)
    r = subprocess.run(["ngspice", "-b", "circuit.cir"], cwd=wd, capture_output=True, text=True, timeout=timeout)
    outp = os.path.join(wd, "out.txt")
    if r.returncode != 0 or not os.path.exists(outp):
        raise RuntimeError("ngspice failed:\n" + r.stdout[-3000:] + r.stderr[-3000:])
    d = np.loadtxt(outp)
    return d[:, 0], d[:, 1], d[:, 3]
