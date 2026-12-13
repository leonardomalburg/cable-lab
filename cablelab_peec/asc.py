"""LTspice schematic (.asc) writer and a reader that turns such a schematic back
into a SPICE netlist (used to check the schematic in ngspice).

Only LTspice's standard symbols are used: voltage, res, ind, cap.  Every pin is
connected by a net label (FLAG) placed exactly on the pin, so no wire geometry is
needed and rows can be laid out freely.  K couplings and, for the "controlled"
variant, the E/F controlled sources are SPICE directives (TEXT "!..." blocks).

Pin offsets (symbol origin at x, y, orientation R0) were taken from copies of
LTspice's own res.asy, cap.asy, ind.asy and voltage.asy (shipped in the
spicelib project's test files):
    res, ind : A (16,16)   B (16,96)
    cap      : A (16,0)    B (16,64)
    voltage  : + (0,16)    - (0,96)
"""
from __future__ import annotations
import re
from .circuit import Circuit, eng

PINS = {"res": [(16, 16), (16, 96)], "ind": [(16, 16), (16, 96)],
        "cap": [(16, 0), (16, 64)], "voltage": [(0, 16), (0, 96)]}
SYM = {"R": "res", "L": "ind", "C": "cap", "V": "voltage"}
PREFIX = {"res": "R", "ind": "L", "cap": "C", "voltage": "V"}
COLS = 40          # symbols per row
DX = 128           # column pitch
ROW_H = {"series": 320, "C": 192, "V": 192}


def write_asc(circ: Circuit, path, title="Cable Lab PEEC circuit", ac=(20, 1e5, 1e8)):
    out = ["Version 4", "SHEET 1 8000 8000"]
    y = 0

    def text(x, y_, s, directive=False):
        s = s.replace("\n", "\\n")
        out.append(f"TEXT {x} {y_} Left 2 {'!' if directive else ';'}{s}")

    def place(e, x, y_):
        sym = SYM[e.kind]
        out.append(f"SYMBOL {sym} {x} {y_} R0")
        out.append(f"SYMATTR InstName {e.name}")
        if e.kind == "V" and e.value.startswith("AC"):
            out.append("SYMATTR Value 0")
            out.append(f"SYMATTR Value2 {e.value}")
        else:
            out.append(f"SYMATTR Value {e.value}")
        if e.kind == "L":
            out.append("SYMATTR SpiceLine Rser=0")
        for (px, py), node in zip(PINS[sym], e.nodes):
            out.append(f"FLAG {x + px} {y_ + py} {node}")

    meta = circ.meta
    text(0, y, f"{title}  |  variant: {circ.variant}  |  {meta['N']} segments, {meta['M']} nodes")
    y += 48
    text(0, y, "S-parameters (50 ohm): source V1 is AC 2 V behind RS = 50 ohm, so the incident wave is 1 V.")
    y += 32
    text(0, y, "Plot S11 = V(p1)-1 and S21 = V(p2): in the plot window use Add Traces and type the expressions;"
               " right-click the axis to switch between Bode (dB/phase) and Cartesian (Re/Im).")
    y += 32
    text(0, y, "Node 0 is the ideal ground plane. Every net is joined by name labels; nodes n<i> are the PEEC"
               " charge cells, x<k> sit between L<k> and R<k>.")
    y += 64
    text(0, y, f".ac dec {ac[0]} {eng(ac[1])} {eng(ac[2])}", directive=True)
    y += 64

    els = circ.elements
    # ---- row 0: source and terminations
    text(0, y, "Row T: source and 50 ohm terminations")
    y += 32
    x = 0
    for e in [e for e in els if e.name in ("V1", "RS", "RL")]:
        place(e, x, y)
        x += 2 * DX
    y += ROW_H["V"]

    # ---- series rows: L_k over R_k
    Ls = [e for e in els if e.kind == "L"]
    Rs = {e.name[1:]: e for e in els if e.kind == "R" and e.name.startswith("R") and e.name[1:].isdigit()}
    for r0 in range(0, len(Ls), COLS):
        chunk = Ls[r0:r0 + COLS]
        text(0, y, f"Row S{r0 // COLS + 1}: series branches, segments {r0}-{r0 + len(chunk) - 1}"
                   " (inductor L<k> on top, its series resistance R<k> below)")
        y += 32
        for c, e in enumerate(chunk):
            place(e, c * DX, y)
            place(Rs[e.name[1:]], c * DX, y + 128)
        y += ROW_H["series"]

    # ---- capacitor rows
    def cap_rows(caps, label):
        nonlocal y
        for r0 in range(0, len(caps), COLS):
            chunk = caps[r0:r0 + COLS]
            text(0, y, f"{label} {r0 // COLS + 1}: {chunk[0].name} ... {chunk[-1].name}")
            y += 48
            for c, e in enumerate(chunk):
                place(e, c * DX, y)
            y += ROW_H["C"]

    cap_rows([e for e in els if e.kind == "C" and e.name.startswith("CG")], "Row CG (node-to-plane capacitors)")
    cap_rows([e for e in els if e.kind == "C" and e.name.startswith("CM")],
             "Row CM (node-to-node capacitors" + (", negative values included" if circ.variant == "exact" else "") + ")")
    cap_rows([e for e in els if e.kind == "C" and e.name.startswith("CX")],
             "Row CX (positive capacitors of the controlled-source realization)")
    vs = [e for e in els if e.kind == "V" and e.name.startswith("VS")]
    for r0 in range(0, len(vs), COLS):
        chunk = vs[r0:r0 + COLS]
        text(0, y, f"Row VS {r0 // COLS + 1}: 0 V current sensors of the controlled-source realization")
        y += 32
        for c, e in enumerate(chunk):
            place(e, c * DX + 32, y)
        y += ROW_H["V"]

    # ---- directive blocks: K couplings, E/F sources
    def directive_blocks(kinds, label, per=200):
        nonlocal y
        lines = [f"{e.name} {' '.join(e.nodes)} {e.value}" for e in els if e.kind in kinds]
        for b0 in range(0, len(lines), per):
            text(0, y, f"{label}, lines {b0 + 1}-{min(b0 + per, len(lines))} of {len(lines)}")
            y += 32
            text(0, y, "\n".join(lines[b0:b0 + per]), directive=True)
            y += 32 * min(per, len(lines) - b0) + 64

    directive_blocks(("K",), "Magnetic couplings K (from the PEEC partial-inductance matrix with images)")
    directive_blocks(("E", "F"), "Controlled sources of the exact positive-capacitor realization")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(out) + "\n")
    return path


def asc_to_netlist(path, dialect="ngspice", outfile=None):
    """Rebuild a netlist from an .asc written by write_asc (standard symbols + flags +
    directives).  Raises if a pin is unconnected."""
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    flags = {}
    for ln in lines:
        if ln.startswith("FLAG "):
            _, x, y, name = ln.split(maxsplit=3)
            flags[(int(x), int(y))] = name
    comps, directives = [], []
    cur = None
    for ln in lines:
        if ln.startswith("SYMBOL "):
            _, sym, x, y, rot = ln.split()
            if rot != "R0":
                raise ValueError("only R0 symbols are supported by this reader")
            cur = dict(sym=sym, x=int(x), y=int(y), attrs={})
            comps.append(cur)
        elif ln.startswith("SYMATTR ") and cur is not None:
            _, key, *val = ln.split(maxsplit=2)
            cur["attrs"][key] = val[0] if val else ""
        elif ln.startswith("TEXT "):
            m = re.match(r"TEXT -?\d+ -?\d+ \w+ \d+ (.)(.*)$", ln)
            if m and m.group(1) == "!":
                directives.extend(m.group(2).split("\\n"))
    net = ["* netlist rebuilt from " + str(path)]
    for c in comps:
        nodes = []
        for px, py in PINS[c["sym"]]:
            key = (c["x"] + px, c["y"] + py)
            if key not in flags:
                raise ValueError(f"{c['attrs'].get('InstName')}: pin at {key} not connected")
            nodes.append(flags[key])
        a = c["attrs"]
        val = a.get("Value", "")
        if "Value2" in a:
            val = (val + " " + a["Value2"]).strip()
            if c["sym"] == "voltage" and val.startswith("0 AC"):
                val = val[2:]
        extra = a.get("SpiceLine", "")
        if dialect == "ngspice" and c["sym"] == "ind":
            extra = re.sub(r"Rser=0\b", "", extra).strip()
        net.append(f"{a['InstName']} {' '.join(nodes)} {val} {extra}".rstrip())
    for d in directives:
        if d.lower().startswith(".ac") or d.startswith("K") or d.startswith("E") or d.startswith("F"):
            net.append(d)
        elif d.strip():
            net.append(d)
    if dialect == "ngspice" and outfile:
        net += [".control", "run", f"wrdata {outfile} v(p1) v(p2)", ".endc"]
    net.append(".end")
    return "\n".join(net) + "\n"
