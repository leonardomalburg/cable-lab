"""Check round-route responses and the actual exported schematic connectivity."""
import tempfile
import unittest
import json
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler
import numpy as np
from bend_sim import simulate_route
from cablelab_peec.asc import asc_to_netlist
from cablelab_peec.spice_run import run_ngspice_S


class RoundedRouteTests(unittest.TestCase):
    def test_http_endpoint(self):
        from server import Handler
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            data = dict(blocks=[{'type': 'bend', 'size': .02, 'turn': 'left'}],
                        diameter_mm=2, height_mm=10, start_hz=1e5, stop_hz=1e8)
            request = Request(f'http://127.0.0.1:{server.server_port}/api/simulate-route',
                              data=json.dumps(data).encode(),
                              headers={'Content-Type': 'application/json'})
            with build_opener(ProxyHandler({})).open(request, timeout=30) as response:
                result = json.load(response)
            self.assertEqual(result['model'], 'peec')
            self.assertTrue(result['schematic'].startswith('Version 4'))
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_schematic_reproduces_bend_and_hairpin_response(self):
        straight = {'type': 'straight', 'size': .1}
        bend = {'type': 'bend', 'size': .02, 'turn': 'left'}
        for blocks in ([straight, bend, straight], [straight, bend, bend, straight]):
            with self.subTest(blocks=blocks), tempfile.TemporaryDirectory() as temp:
                result = simulate_route(dict(blocks=blocks, diameter_mm=2, height_mm=10,
                                             start_hz=1e5, stop_hz=1e8))
                path = Path(temp) / 'route.asc'
                path.write_text(result['schematic'], encoding='utf-8')
                net = asc_to_netlist(path, outfile='out.txt')
                f, s11, s21 = run_ngspice_S(net, workdir=temp, timeout=180)
                rows = result['rows']
                expected11 = np.array([complex(*r['s11']) for r in rows])
                expected21 = np.array([complex(*r['s21']) for r in rows])
                np.testing.assert_allclose(f, [r['f'] for r in rows])
                self.assertLess(float(np.max(abs(s11 - expected11))), 1e-6)
                self.assertLess(float(np.max(abs(s21 - expected21))), 1e-6)

    def test_invalid_height_rejected(self):
        with self.assertRaises(ValueError):
            simulate_route(dict(blocks=[{'type': 'bend', 'size': .02, 'turn': 'left'}],
                                diameter_mm=2, height_mm=1, start_hz=1e5, stop_hz=1e8))


if __name__ == '__main__':
    unittest.main()
