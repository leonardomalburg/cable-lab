"""Checks physical endpoints and length, independent of screen rendering."""

import math
import unittest

from geometry import build_route


class RouteTest(unittest.TestCase):
    def test_left_bend_and_following_straight(self):
        route = build_route([{'type': 'straight', 'grid_units': 10},
                             {'type': 'bend', 'grid_units': 3, 'turn': 'left'},
                             {'type': 'straight', 'grid_units': 5}], 0.02)
        end = route['blocks'][-1]['end_m']
        self.assertAlmostEqual(end[0], 0.13)
        self.assertAlmostEqual(end[1], 0.08)
        self.assertAlmostEqual(end[2], 0.02)
        self.assertAlmostEqual(route['total_length_m'], 0.15 + 0.03 * math.pi / 2)
        for a, b in zip(route['blocks'], route['blocks'][1:]):
            self.assertEqual(a['end_m'], b['start_m'])

    def test_mirrored_bend(self):
        left = build_route([{'type': 'bend', 'grid_units': 3, 'turn': 'left'}], .02)
        right = build_route([{'type': 'bend', 'grid_units': 3, 'turn': 'right'}], .02)
        self.assertAlmostEqual(left['blocks'][0]['end_m'][0], right['blocks'][0]['end_m'][0])
        self.assertAlmostEqual(left['blocks'][0]['end_m'][1], -right['blocks'][0]['end_m'][1])
        self.assertAlmostEqual(left['total_length_m'], right['total_length_m'])

    def test_invalid_blocks(self):
        for blocks in ([], [{'type': 'bend', 'grid_units': 3}],
                       [{'type': 'straight', 'grid_units': 1.5}]):
            with self.assertRaises(ValueError):
                build_route(blocks, .02)


if __name__ == '__main__':
    unittest.main()
