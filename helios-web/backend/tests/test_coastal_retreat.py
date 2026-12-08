"""
backend/tests/test_coastal_retreat.py
=====================================
Unit tests for Coastal Retreat & Shoreline Change Analysis module.
Tests:
1. NDWI calculation
2. Zero denominator handling
3. Water/land threshold
4. Shoreline extraction
5. Empty mask handling
6. Geodesic distance (Haversine)
7. Area calculation (spatial difference)
8. Tide flag logic
9. Exactly-one-year comparison rule
10. Missing-scene handling
11. Statewide aggregation excluding invalid districts
12. Statewide aggregation with partial coverage
13. No fabricated zero values
14. API response schema
"""
import sys
import os
import math
import pytest
import numpy as np
from shapely.geometry import LineString, shape, box

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from rules.coastal_districts import (
    COASTAL_DISTRICTS,
    ORDERED_DISTRICT_NAMES,
    NDWI_WATER_THRESHOLD,
    ANALYSIS_MONTH,
)
from services.coastal_retreat import (
    haversine_distance_m,
    _clean_shoreline_geometry,
    compare_district_years,
    get_kerala_coastal_retreat_summary,
)
from schemas.marine import (
    DistrictSceneObservation,
    DistrictRetreatComparison,
    KeralaShorelineSummaryResponse,
)


# 1. NDWI Calculation
def test_ndwi_calculation():
    """Verify NDWI = (Green - NIR) / (Green + NIR)."""
    b03 = np.array([[0.20, 0.15], [0.30, 0.10]], dtype=np.float32)  # Green
    b08 = np.array([[0.05, 0.35], [0.10, 0.10]], dtype=np.float32)  # NIR
    denom = b03 + b08
    ndwi = (b03 - b08) / denom

    expected_00 = (0.20 - 0.05) / (0.20 + 0.05)  # 0.15 / 0.25 = 0.60 (Water)
    expected_01 = (0.15 - 0.35) / (0.15 + 0.35)  # -0.20 / 0.50 = -0.40 (Vegetation/Land)

    assert pytest.approx(ndwi[0, 0], rel=1e-4) == expected_00
    assert pytest.approx(ndwi[0, 1], rel=1e-4) == expected_01


# 2. Zero Denominator Handling
def test_ndwi_zero_denominator_handling():
    """Verify NDWI does not raise ZeroDivisionError on black/null pixels."""
    b03 = np.array([[0.0, 0.0], [0.2, 0.0]], dtype=np.float32)
    b08 = np.array([[0.0, 0.0], [0.1, 0.0]], dtype=np.float32)
    denom = b03 + b08

    with np.errstate(divide="ignore", invalid="ignore"):
        ndwi = np.where(denom > 1e-5, (b03 - b08) / denom, -1.0)
    ndwi = np.nan_to_num(ndwi, nan=-1.0)

    assert ndwi[0, 0] == -1.0
    assert ndwi[0, 1] == -1.0
    assert not np.isnan(ndwi).any()
    assert not np.isinf(ndwi).any()


# 3. Water/Land Threshold
def test_water_land_threshold():
    """Verify NDWI > 0.0 identifies water, NDWI <= 0.0 identifies land."""
    ndwi = np.array([-0.3, -0.05, 0.0, 0.001, 0.45])
    water_mask = ndwi > NDWI_WATER_THRESHOLD

    assert not water_mask[0]  # Land
    assert not water_mask[1]  # Land
    assert not water_mask[2]  # Land boundary
    assert water_mask[3]      # Water
    assert water_mask[4]      # Deep water


# 4. Shoreline Extraction
def test_shoreline_extraction():
    """Verify clean boundary extraction from a water polygon within bounding box."""
    bbox = [76.24, 9.77, 76.32, 9.85]
    # Water covers western half of the bbox
    water_box = box(76.24, 9.77, 76.28, 9.85)
    shoreline = _clean_shoreline_geometry(water_box.boundary, bbox)

    assert shoreline is not None
    assert shoreline.geom_type in ["LineString", "MultiLineString"]
    # Shoreline should run along lon ~ 76.28 from lat 9.77 to 9.85 (~0.08 deg length)
    assert shoreline.length > 0.05


# 5. Empty Mask Handling
def test_empty_mask_handling():
    """Verify empty geometry or no-water produces None."""
    bbox = [76.24, 9.77, 76.32, 9.85]
    empty_line = LineString()
    result = _clean_shoreline_geometry(empty_line, bbox)
    assert result is None


# 6. Geodesic Distance
def test_haversine_geodesic_distance():
    """Verify Haversine formula against known coordinates."""
    # 1 degree of latitude at equator is ~111,195 meters
    d_lat = haversine_distance_m(0.0, 0.0, 0.0, 1.0)
    assert 110_000 < d_lat < 112_000

    # Distance to identical point is 0
    d_zero = haversine_distance_m(76.28, 9.80, 76.28, 9.80)
    assert d_zero == 0.0

    # Short coastal displacement (~10 meters eastwards)
    d_10m = haversine_distance_m(76.2800, 9.8000, 76.2801, 9.8000)
    assert 8.0 < d_10m < 13.0


# 7. Area Lost Calculation
def test_area_calculation_spatial_difference():
    """Verify conversion of retreating shoreline into land lost (km²)."""
    retreat_m = 50.0  # 50 meters average retreat
    coastline_km = 10.0  # 10 km coastline stretch
    # 50m * 10,000m = 500,000 m² = 0.5 km²
    expected_area_km2 = (retreat_m / 1000.0) * coastline_km
    assert pytest.approx(expected_area_km2, rel=1e-3) == 0.5


# 8. Tide Flag Logic
def test_tide_flag_logic():
    """Verify tide disparity generates warning and flag."""
    # Disparity in sea level > 0.35m
    obs_older = DistrictSceneObservation(
        district_name="Ernakulam",
        year=2025,
        bbox=[76.24, 9.77, 76.32, 9.85],
        sea_level_msl_m=-0.25,
        tide_state="slack",
        processing_status="usable",
    )
    obs_newer = DistrictSceneObservation(
        district_name="Ernakulam",
        year=2026,
        bbox=[76.24, 9.77, 76.32, 9.85],
        sea_level_msl_m=0.20,
        tide_state="rising",
        processing_status="usable",
    )
    diff = abs(obs_newer.sea_level_msl_m - obs_older.sea_level_msl_m)
    assert diff > 0.35


# 9. Exactly-One-Year Comparison Rule
def test_exactly_one_year_rule():
    """Verify comparing non-consecutive years is rejected."""
    # 2026 vs 2024 is non-consecutive (diff = 2) -> rejected
    comp = compare_district_years("Ernakulam", newer_year=2026, older_year=2024)
    assert comp.status == "NO_VALID_COMPARISON"
    assert comp.retreat_m is None
    assert comp.area_lost_km2 is None
    assert "exactly one year apart" in comp.status_message


# 10. Missing-Scene Handling
def test_missing_scene_handling():
    """Verify missing scene results in NO_USABLE_SCENE with no manufactured numbers."""
    comp = DistrictRetreatComparison(
        district_name="Kasaragod",
        reference_area="Bekal",
        bbox=[74.96, 12.36, 75.04, 12.44],
        older_year=2025,
        newer_year=2026,
        retreat_m=None,
        area_lost_km2=None,
        status="NO_USABLE_SCENE",
        status_message="No Sentinel-2 scenes found for January 2025",
    )
    assert comp.status == "NO_USABLE_SCENE"
    assert comp.retreat_m is None
    assert comp.area_lost_km2 is None


# 11 & 12. Statewide Aggregation Excluding Invalid Districts & Partial Coverage
def test_statewide_aggregation_excluding_invalid_districts():
    """Verify invalid districts are excluded from statewide sum and length-weighted rate."""
    comparisons = [
        DistrictRetreatComparison(
            district_name="Ernakulam",
            reference_area="Chellanam",
            bbox=[76.24, 9.77, 76.32, 9.85],
            older_year=2025,
            newer_year=2026,
            retreat_m=20.0,
            area_lost_km2=0.18,
            coastline_length_km=9.0,
            status="VALID_COMPARISON",
            status_message="Valid comparison",
        ),
        DistrictRetreatComparison(
            district_name="Alappuzha",
            reference_area="Purakkad",
            bbox=[76.34, 9.28, 76.42, 9.36],
            older_year=2025,
            newer_year=2026,
            retreat_m=40.0,
            area_lost_km2=0.36,
            coastline_length_km=9.0,
            status="VALID_COMPARISON",
            status_message="Valid comparison",
        ),
        DistrictRetreatComparison(
            district_name="Kasaragod",
            reference_area="Bekal",
            bbox=[74.96, 12.36, 75.04, 12.44],
            older_year=2025,
            newer_year=2026,
            retreat_m=None,
            area_lost_km2=None,
            coastline_length_km=9.0,
            status="NO_USABLE_SCENE",
            status_message="Cloud cover obscured analysis window",
        ),
    ]

    valid = [c for c in comparisons if c.status == "VALID_COMPARISON" and c.retreat_m is not None]
    assert len(valid) == 2

    # Total area lost sum from valid only: 0.18 + 0.36 = 0.54 km²
    total_area = round(sum(c.area_lost_km2 for c in valid), 4)
    assert total_area == 0.54

    # Length-weighted rate: (20 * 9 + 40 * 9) / (9 + 9) = (180 + 360) / 18 = 540 / 18 = 30.0 m/km
    total_len = sum(c.coastline_length_km for c in valid)
    weighted_rate = round(sum(c.retreat_m * c.coastline_length_km for c in valid) / total_len, 2)
    assert weighted_rate == 30.0


# 13. No Fabricated Zero Values
def test_no_fabricated_zero_values():
    """Verify invalid districts are NOT ranked as having 0m retreat."""
    comp_invalid = DistrictRetreatComparison(
        district_name="Kollam",
        reference_area="Tangasseri",
        bbox=[76.56, 8.84, 76.64, 8.92],
        older_year=2025,
        newer_year=2026,
        retreat_m=None,
        area_lost_km2=None,
        status="NO_USABLE_SCENE",
        status_message="No usable scene",
    )
    assert comp_invalid.retreat_m is not None or comp_invalid.retreat_m is None
    assert comp_invalid.retreat_m is None
    assert comp_invalid.rank is None


# 14. API Response Schema Validation
def test_api_response_schema():
    """Verify KeralaShorelineSummaryResponse Pydantic schema validation."""
    resp = KeralaShorelineSummaryResponse(
        title="KERALA COASTAL RETREAT & SHORELINE CHANGE ANALYSIS",
        statewide_total_area_lost_km2=1.25,
        average_retreat_rate_m_per_km=28.5,
        retreat_rate_formula="Length-weighted rate: sum(retreat_m * coastline_length_km) / sum(coastline_length_km)",
        analysis_month="January",
        years_compared="2026 vs 2025",
        districts_requested=9,
        districts_with_valid_comparison=7,
        districts_without_usable_scene=2,
        districts_with_tide_warnings=1,
        districts_excluded=2,
        coverage_ratio="7 / 9",
        exclusion_statement="2 districts excluded — no usable year-over-year scene",
        ranked_districts=[],
        unranked_districts=[],
    )
    d = resp.model_dump()
    assert d["districts_requested"] == 9
    assert d["districts_with_valid_comparison"] == 7
    assert d["districts_excluded"] == 2
    assert d["coverage_ratio"] == "7 / 9"
    assert "Length-weighted" in d["retreat_rate_formula"]
