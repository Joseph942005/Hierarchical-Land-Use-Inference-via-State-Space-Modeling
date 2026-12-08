"""
backend/models/test_inference.py
================================
Verification & integration tests for active Marine Intelligence modules.
"""
from __future__ import annotations

import os
import sys
import unittest

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from services.environment import get_live_environment
from services.satellite import compute_drift_and_eta


class TestHeliosMarinePipeline(unittest.TestCase):

    def test_01_marine_live_environment(self):
        """Tests Open-Meteo live marine environment fetching."""
        env = get_live_environment(9.802, 76.281, force_refresh=False)
        self.assertIsNotNone(env)
        self.assertIsNotNone(env.sea_surface_temperature_c)
        self.assertIsNotNone(env.wave_height_m)
        self.assertIsNotNone(env.wind_speed_10m_kmh)
        self.assertIsNotNone(env.tidal_phase)

    def test_02_marine_drift_physics(self):
        """Tests hydrodynamic Ekman drift calculation."""
        res = compute_drift_and_eta(
            current_velocity_ms=0.35,
            current_direction_deg=220.0,
            wind_speed_kmh=15.0,
            wind_direction_from_deg=270.0,
            distance_to_shore_km=5.0,
        )
        self.assertIsNotNone(res.speed_ms)
        self.assertGreater(res.speed_ms, 0.0)
        self.assertIsNotNone(res.direction_deg)
        self.assertIsNotNone(res.description)


if __name__ == "__main__":
    unittest.main(verbosity=2)
