"""Local development interface for the straight-wire simulation."""

import json
import math
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
import webbrowser

from cable import line_s, make_ltspice_netlist, make_ltspice_schematic, make_netlist, parameters, simulate

ROOT = Path(__file__).parent
HOST, PORT = '127.0.0.1', 8765


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, content_type):
        self.send_response(code)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/':
            self.send(200, (ROOT / 'index.html').read_bytes(), 'text/html; charset=utf-8')
        else:
            self.send(404, b'Not found', 'text/plain')

    def do_POST(self):
        origin = self.headers.get('Origin', '')
        if origin and urlparse(origin).netloc not in (f'{HOST}:{PORT}', f'localhost:{PORT}'):
            self.send(403, b'Forbidden origin', 'text/plain')
            return
        if self.path not in ('/api/simulate','/api/simulate-route','/api/assistant') or self.headers.get_content_type() != 'application/json':
            self.send(404, b'Not found', 'text/plain')
            return
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 10000:
                raise ValueError('Invalid request size')
            req = json.loads(self.rfile.read(size))
            if self.path == '/api/simulate-route':
                from bend_sim import simulate_route
                self.send(200, json.dumps(simulate_route(req), allow_nan=False).encode(), 'application/json')
                return
            if self.path == '/api/assistant':
                from assistant import ask
                result=ask(req.get('key'),req.get('message'),req.get('current_length'),req.get('diameter_mm'),req.get('height_mm'),req.get('blocks'),req.get('selected_block'),req.get('history'))
                self.send(200,json.dumps(result).encode(),'application/json')
                return
            length = float(req['length_m'])
            radius = float(req['diameter_mm']) / 2000
            height = float(req['height_mm']) / 1000
            start, stop = float(req['start_hz']), float(req['stop_hz'])
            n = int(req['sections'])
            if not all(math.isfinite(x) for x in (length, radius, height, start, stop)):
                raise ValueError('All values must be finite')
            if not (0 < length <= 1000 and 1 <= n <= 1000 and 1 <= start < stop <= 1e9):
                raise ValueError('Check length, section count, and frequency range')
            netlist = make_netlist(length, radius, height, n, start, stop, 30, 50)
            rows = simulate(netlist)
            r, inductance, capacitance = parameters(length, radius, height)
            results = [{'f': f, 's11': [s11.real, s11.imag], 's21': [s21.real, s21.imag],
                        'ref11': [z11.real, z11.imag], 'ref21': [z21.real, z21.imag]}
                       for f, s11, s21 in rows
                       for z11, z21 in [line_s(f, length, r, inductance, capacitance, 50)]]
            skin_summary = None
            if req.get('skin_comparison', False):
                try:
                    from skin_effect import line_s_with_skin, internal_impedance
                except ImportError as exc:
                    raise RuntimeError('Skin comparison needs SciPy installed in the Python environment running Cable Lab.') from exc
                for row in results:
                    skin11, skin21 = line_s_with_skin(row['f'], length, radius, height, 50)
                    row.update(skin11=[skin11.real, skin11.imag], skin21=[skin21.real, skin21.imag])
                last_f = results[-1]['f']
                z_internal = internal_impedance(last_f, radius)
                skin_summary = {'f': last_f, 'r': z_internal.real, 'l_internal': z_internal.imag/(2*math.pi*last_f)}
            portable = make_ltspice_netlist(length, radius, height, n, start, stop, 30, 50)
            payload = {'rows': results, 'r': r, 'l': inductance, 'c': capacitance,
                       'netlist': portable, 'schematic': make_ltspice_schematic(length, radius, height, n, start, stop, 30, 50), 'sections': n, 'skin_summary': skin_summary}
            self.send(200, json.dumps(payload, allow_nan=False).encode(), 'application/json')
        except (ValueError, KeyError, TypeError, RuntimeError, OSError) as exc:
            self.send(400, json.dumps({'error': str(exc)}).encode(), 'application/json')


if __name__ == '__main__':
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f'Cable Lab: http://{HOST}:{PORT}  (Ctrl+C to stop)', flush=True)
    if '--no-browser' not in sys.argv:
        webbrowser.open(f'http://{HOST}:{PORT}')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
