"""Compare the ngspice ladder with the uniform-line analytical solution."""

from cable import line_s, make_ltspice_netlist, make_netlist, parameters, simulate

length, radius, height, port = 1.0, 0.001, 0.02, 50.0
start, stop, points = 1e5, 1e8, 20
r, inductance, capacitance = parameters(length, radius, height)
previous = None
print('Sections | max complex S11 error | max complex S21 error')
for n in (10, 20, 40, 80):
    rows = simulate(make_netlist(length, radius, height, n, start, stop, points, port))
    errors = []
    for f, s11, s21 in rows:
        a11, a21 = line_s(f, length, r, inductance, capacitance, port)
        errors.append((abs(s11 - a11), abs(s21 - a21)))
    max11 = max(x[0] for x in errors)
    max21 = max(x[1] for x in errors)
    print(f'{n:8d} | {max11:21.7g} | {max21:21.7g}')
    if previous is not None and not (max11 < previous[0] and max21 < previous[1]):
        raise SystemExit('Convergence check failed')
    previous = max11, max21
if previous[0] >= 1e-4 or previous[1] >= 1e-4:
    raise SystemExit('Reference comparison exceeded tolerance')
print('PASS: both responses converge and the 80-section error is below 1e-4.')
export = make_ltspice_netlist(length, radius, height, 80, start, stop, points, port)
assert '.control' not in export and '.endc' not in export
assert '.ac dec 20 100000 100000000' in export and export.rstrip().endswith('.end')
print('PASS: LTspice export contains a standard AC analysis and no ngspice control block.')
