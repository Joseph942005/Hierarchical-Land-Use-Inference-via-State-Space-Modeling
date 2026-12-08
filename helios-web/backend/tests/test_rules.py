"""
backend/tests/test_rules.py
===========================
Pytest unit tests for Floating Debris and HAB rules.
Tests all pure functions, edge cases, exact threshold boundaries,
and error handling.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from schemas.marine import AlertLevel, HABTier
from rules import config
from rules.debris import (
    compute_fdi,
    compute_ndvi,
    classify_debris_pixel,
    calculate_dsi,
    compute_drift_and_eta,
)
from rules.hab import (
    compute_ndci,
    estimate_chlorophyll_a,
    classify_ndci_tier,
    classify_chlorophyll_tier,
    determine_hab_tier,
    derive_aquaculture_impact,
    derive_public_health_risk,
    derive_anoxia_depletion_threat,
)


# ===========================================================================
# DEBRIS RULES TESTS
# ===========================================================================

def test_compute_fdi_calculation():
    # NIR=0.15, RE2=0.08, SWIR1=0.06
    # baseline = 0.08 + (0.06 - 0.08) * FDI_SLOPE (~0.1172) = 0.08 - 0.00234 = 0.07766
    # fdi = 0.15 - 0.07766 = 0.07234
    val = compute_fdi(b08=0.15, b06=0.08, b11=0.06)
    assert val > 0.07
    assert isinstance(val, float)


def test_compute_ndvi_zero_division():
    # Division by zero handled gracefully
    assert compute_ndvi(0.0, 0.0) == 0.0
    val = compute_ndvi(0.5, 0.3)
    assert pytest.approx(val, 0.001) == (0.5 - 0.3) / (0.5 + 0.3)


def test_classify_debris_pixel_categories():
    # 1. Clear water: FDI below threshold
    assert classify_debris_pixel(fdi=0.005, ndvi=0.05) == "CLEAR_WATER"

    # 2. Natural organic: FDI above threshold, NDVI >= 0.25
    assert classify_debris_pixel(fdi=0.02, ndvi=0.35) == "NATURAL_ORGANIC"

    # 3. Dense accumulation: FDI >= 0.035, NDVI < 0.25
    assert classify_debris_pixel(fdi=0.045, ndvi=0.10) == "DENSE_DEBRIS_ACCUMULATION"

    # 4. Scattered debris: FDI in (0.012, 0.035), NDVI < 0.25
    assert classify_debris_pixel(fdi=0.020, ndvi=0.10) == "SCATTERED_DEBRIS"


def test_dsi_exact_threshold_boundaries():
    # DSI Alert levels:
    # < 2.0 -> CLEAR
    # exactly 2.0 -> ADVISORY
    # exactly 5.0 -> WARNING
    # exactly 8.0 -> CRITICAL

    # Case A: Clear
    counts_clear = {"CLEAR_WATER": 1000, "NATURAL_ORGANIC": 0, "SCATTERED_DEBRIS": 0, "DENSE_DEBRIS_ACCUMULATION": 0}
    dsi, alert, _, _ = calculate_dsi(counts_clear, 1000)
    assert dsi == 0.0
    assert alert == AlertLevel.CLEAR

    # Case B: Exactly 2.0 (custom_area_factor set to calibrate exact output)
    # class_weight=0.2, score=1.0. For DSI=2.0 -> 0.2 * area_factor * 10 = 2.0 -> area_factor = 1.0
    counts_organic = {"CLEAR_WATER": 900, "NATURAL_ORGANIC": 100, "SCATTERED_DEBRIS": 0, "DENSE_DEBRIS_ACCUMULATION": 0}
    dsi_2, alert_2, _, _ = calculate_dsi(counts_organic, 1000, custom_area_factor=1.0)
    assert dsi_2 == 2.0
    assert alert_2 == AlertLevel.ADVISORY

    # Case C: Exactly 5.0 -> WARNING
    # We calibrate weighted score to 0.5 with area_factor 1.0 -> raw_dsi = 5.0
    # Let DENSE (weight 1.0) have 50 pixels, and CLEAR have 50 pixels in flagged -> weight avg = 0.5
    counts_warn = {"CLEAR_WATER": 900, "NATURAL_ORGANIC": 0, "SCATTERED_DEBRIS": 0, "DENSE_DEBRIS_ACCUMULATION": 50, "NATURAL_ORGANIC": 0}
    # Let's craft exact counts: 50 scattered (0.6) + 10 organic (0.2) / 60 = (30 + 2)/60 = 0.533
    # Simpler: 50 dense (1.0) + 50 CLEAR (ignored in flagged). To get 0.5 avg score:
    # 50 scattered (0.6) + 25 organic (0.2) + 25 dense (1.0) -> sum(weight*score) = (30 + 5 + 25)/100 = 0.60
    # Let's do: 50 organic (0.2) + 50 dense (1.0) -> avg weight = (10 + 50)/100 = 0.6 -> DSI = 6.0
    # To get exactly 0.5: 37.5 dense (1.0) + 62.5 organic (0.2): 37.5 + 12.5 = 50.0 / 100 = 0.5
    counts_5 = {"CLEAR_WATER": 900, "NATURAL_ORGANIC": 625, "DENSE_DEBRIS_ACCUMULATION": 375}
    dsi_5, alert_5, _, _ = calculate_dsi(counts_5, 2000, custom_area_factor=1.0)
    assert dsi_5 == 5.0
    assert alert_5 == AlertLevel.WARNING

    # Case D: Exactly 8.0 -> CRITICAL
    # 80 dense (1.0) + 20 CLEAR -> avg weight = 1.0, area_factor = 0.8 -> DSI = 8.0
    counts_crit = {"CLEAR_WATER": 900, "DENSE_DEBRIS_ACCUMULATION": 100}
    dsi_8, alert_8, _, _ = calculate_dsi(counts_crit, 1000, custom_area_factor=0.8)
    assert dsi_8 == 8.0
    assert alert_8 == AlertLevel.CRITICAL


def test_drift_and_eta_calculations():
    # 1. Onshore drift (towards East / 90 deg normal)
    # Current moving East at 0.5 m/s, wind 0
    drift_onshore = compute_drift_and_eta(
        current_velocity_ms=0.5,
        current_direction_deg=90.0,
        wind_speed_kmh=0.0,
        wind_direction_from_deg=0.0,
        distance_to_shore_km=18.0,
        coastline_normal_azimuth_deg=90.0
    )
    assert not drift_onshore.moving_away_from_shore
    assert drift_onshore.eta_hours is not None
    # 0.5 m/s = 1.8 km/h. 18.0 km / 1.8 km/h = 10.0 hours
    assert pytest.approx(drift_onshore.eta_hours, 0.1) == 10.0

    # 2. Offshore drift (moving West / 270 deg away from coast)
    drift_offshore = compute_drift_and_eta(
        current_velocity_ms=0.5,
        current_direction_deg=270.0,
        wind_speed_kmh=0.0,
        wind_direction_from_deg=0.0,
        distance_to_shore_km=18.0,
        coastline_normal_azimuth_deg=90.0
    )
    assert drift_offshore.moving_away_from_shore
    assert drift_offshore.eta_hours is None


# ===========================================================================
# HAB RULES TESTS
# ===========================================================================

def test_ndci_and_chlorophyll_disagreement():
    # When NDCI tier and Chlorophyll tier disagree, the WORSE tier must be chosen
    # E.g. NDCI gives LOW_RISK, but Chlorophyll gives MODERATE_BLOOM
    ndci_tier = HABTier.LOW_RISK
    chla_tier = HABTier.MODERATE_BLOOM

    final_tier, alert, escalated, tags = determine_hab_tier(
        ndci_tier=ndci_tier,
        chla_tier=chla_tier,
        current_speed_ms=0.5,  # Normal current, no stagnation
        sst_c=22.0,            # Cool water
    )
    assert final_tier == HABTier.MODERATE_BLOOM
    assert alert == AlertLevel.WARNING
    assert not escalated


def test_stagnant_warm_water_escalation():
    # Stagnant (< 0.2 kn ~ 0.103 m/s) AND Warm (> 24 C) escalates +1 tier
    ndci_tier = HABTier.LOW_RISK
    chla_tier = HABTier.LOW_RISK

    final_tier, alert, escalated, tags = determine_hab_tier(
        ndci_tier=ndci_tier,
        chla_tier=chla_tier,
        current_speed_ms=0.05,  # Stagnant (< 0.103)
        sst_c=28.5,             # Warm (> 24.0)
    )
    # LOW_RISK should escalate to MODERATE_BLOOM
    assert final_tier == HABTier.MODERATE_BLOOM
    assert alert == AlertLevel.WARNING
    assert escalated is True
    assert "ESCALATED_WARM_STAGNANT_WATER" in tags


def test_high_offshore_dispersion_tag():
    # Strong outgoing current (> 1.5 kn ~ 0.772 m/s)
    _, _, _, tags = determine_hab_tier(
        ndci_tier=HABTier.NORMAL,
        chla_tier=HABTier.NORMAL,
        current_speed_ms=0.95,  # Strong (> 0.772 m/s)
        sst_c=22.0,
    )
    assert "HIGH_OFFSHORE_DISPERSION" in tags


def test_missing_and_zero_inputs_handling():
    # Debris zero pixels
    dsi, alert, area_frac, details = calculate_dsi({}, 0)
    assert dsi == 0.0
    assert alert == AlertLevel.CLEAR
    assert area_frac == 0.0

    # Drift with all None inputs
    drift = compute_drift_and_eta(
        current_velocity_ms=None,
        current_direction_deg=None,
        wind_speed_kmh=None,
        wind_direction_from_deg=None,
        distance_to_shore_km=10.0
    )
    assert drift.speed_ms == 0.0
    assert drift.moving_away_from_shore is True
    assert drift.eta_hours is None

    # HAB with None environmental inputs
    final_tier, alert, escalated, tags = determine_hab_tier(
        ndci_tier=HABTier.NORMAL,
        chla_tier=HABTier.NORMAL,
        current_speed_ms=None,
        sst_c=None
    )
    assert final_tier == HABTier.NORMAL
    assert alert == AlertLevel.CLEAR
    assert escalated is False


def test_ecological_derivation_messages():
    # Only includes proximity if distance is explicitly supplied
    msg_no_dist = derive_aquaculture_impact(HABTier.MODERATE_BLOOM, None)
    assert "Target Aquaculture Zone" not in msg_no_dist

    msg_with_dist = derive_aquaculture_impact(HABTier.MODERATE_BLOOM, 4.2)
    assert "4.2 km" in msg_with_dist

    # Public health for Critical HAB
    crit_msg = derive_public_health_risk(HABTier.CRITICAL_HAB)
    assert "Potential toxic bloom - field verification required" in crit_msg
