"""Check that generated schematic connections reproduce the ngspice ladder."""
import math
import unittest
from cable import make_ltspice_schematic, make_netlist, simulate


def schematic_netlist(schematic, sections):
    """Read the limited symbols used here into a netlist for an independent check."""
    parent = {}
    def root(p):
        parent.setdefault(p,p)
        if parent[p] != p: parent[p] = root(parent[p])
        return parent[p]
    def join(a,b):
        parent[root(a)] = root(b)
    lines=schematic.splitlines()
    flags=[]
    for line in lines:
        fields=line.split()
        if fields and fields[0]=='WIRE':
            join((int(fields[1]),int(fields[2])),(int(fields[3]),int(fields[4])))
        elif fields and fields[0]=='FLAG':
            flags.append(((int(fields[1]),int(fields[2])), fields[3]))
    names={}
    for point,name in flags:
        if name in names: join(point,names[name])
        else: names[name]=point
    node_names={root(point):name for name,point in names.items()}
    def node(point):
        p=root(point)
        if p not in node_names: node_names[p]='x%d'%len(node_names)
        return node_names[p]
    devices=[]
    current=None
    for line in lines:
        fields=line.split()
        if not fields: continue
        if fields[0]=='SYMBOL':
            current={'kind':fields[1], 'x':int(fields[2]), 'y':int(fields[3]), 'orientation':fields[4]}
            devices.append(current)
        elif fields[0]=='SYMATTR' and current is not None:
            current[fields[1]]=' '.join(fields[2:])
    result=['* Schematic connectivity check']
    for d in devices:
        x,y=d['x'],d['y']; kind=d['kind']; orient=d['orientation']
        if kind in ('res','ind') and orient=='R90': pins=((x-16,y+16),(x-96,y+16))
        elif kind=='res' and orient=='R0': pins=((x+16,y+16),(x+16,y+96))
        elif kind=='cap' and orient=='R0': pins=((x+16,y),(x+16,y+64))
        elif kind=='voltage' and orient=='R0': pins=((x,y+16),(x,y+96))
        else: raise AssertionError((kind,orient))
        value='AC 2' if kind=='voltage' and d.get('Value2')=='AC 2' else d['Value']
        result.append(f"{d['InstName']} {node(pins[0])} {node(pins[1])} {value}")
    result += ['.control','set noaskquit','set wr_singlescale','set wr_vecnames',
               'ac dec 30 100000 100000000', 'let s11 = v(n0)-1',f'let s21 = v(n{sections})',
               'let s11re = real(s11)','let s11im = imag(s11)',
               'let s21re = real(s21)','let s21im = imag(s21)',
               'wrdata result.dat s11re s11im s21re s21im','quit','.endc','.end','']
    return '\n'.join(result)


class SchematicChecks(unittest.TestCase):
    def test_schematic_connections_match_existing_ladder(self):
        for sections in (1, 3, 8, 9, 28):
            with self.subTest(sections=sections):
                schematic=make_ltspice_schematic(1,.001,.02,sections,1e5,1e8,30)
                reference=simulate(make_netlist(1,.001,.02,sections,1e5,1e8,30))
                rendered=simulate(schematic_netlist(schematic,sections))
                self.assertEqual(len(reference),len(rendered))
                self.assertLess(max(max(abs(a[1]-b[1]),abs(a[2]-b[2])) for a,b in zip(reference,rendered)), 1e-8)

if __name__=='__main__': unittest.main()
