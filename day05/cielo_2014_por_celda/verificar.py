"""Pruebas de invariantes físicos y de conteo, sin red ni atlas global."""
import unittest
import numpy as np
from mapa import limiting_magnitude, percentages


class ModelChecks(unittest.TestCase):
    """Casos pequeños con resultados verificables independientemente."""

    def test_dark_threshold(self):
        self.assertAlmostEqual(float(limiting_magnitude(np.array(0.), .174)), 6.6247114103, places=8)

    def test_more_light_reduces_threshold(self):
        limits = limiting_magnitude(np.array([0., .1, 1., 10.]), .174)
        self.assertTrue(np.all(np.diff(limits) < 0))

    def test_counts_boundary_and_missing(self):
        fractions, count = percentages(np.array([1., 2., 3., 4.]), np.array([1., 2., 4., np.nan]), 4.)
        np.testing.assert_allclose(fractions[:3], [25., 50., 100.])
        self.assertEqual(count, 4)
        self.assertTrue(np.isnan(fractions[3]))

    def test_empty_reference(self):
        with self.assertRaises(ValueError):
            percentages(np.array([8.]), np.array([3.]), 6.)


if __name__ == '__main__':
    unittest.main()
