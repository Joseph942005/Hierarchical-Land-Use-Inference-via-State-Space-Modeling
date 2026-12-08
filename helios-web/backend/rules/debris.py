"""
backend/rules/debris.py
=======================
Pure Python functions for Floating Debris detection, classification,
Debris Severity Index (DSI) calculation, and drift trajectory estimation.
Zero side-effects, fully deterministic and unit-testable.
"""
from __future__ import annotations

import math
from typing import Dict, List, Tuple, Optional, Any
from schemas.marine import AlertLevel, DriftVector, DebrisClassDetail
from rules import config


def compute_fdi(b08: float, b06: float, b11: float) -> float:
    """
    Computes Floating Debris Index (FDI).
    FDI = NIR - (RE2 + (SWIR1 - RE2) * FDI_SLOPE)
    """
    baseline = b06 + (b11 - b06) * config.FDI_SLOPE
    return b08 - baseline


def compute_ndvi(b08: float, b04: float) -> float:
    """
    Computes Normalized Difference Vegetation Index (NDVI).
    (B08 - B04) / (B08 + B04)
    """
    denom = b08 + b04
    if abs(denom) < 1e-7:
        return 0.0
    return (b08 - b04) / denom


def classify_debris_pixel(fdi: float, ndvi: float) -> str:
    """
    Deterministic rule-based pixel classification:
    - If FDI <= FDI_DEBRIS_THRESHOLD -> CLEAR_WATER
    - If FDI > FDI_DEBRIS_THRESHOLD and NDVI >= NDVI_ORGANIC_THRESHOLD -> NATURAL_ORGANIC
    - If FDI >= FDI_DENSE_THRESHOLD -> DENSE_DEBRIS_ACCUMULATION
    - Otherwise -> SCATTERED_DEBRIS
    """
    if fdi <= config.FDI_DEBRIS_THRESHOLD:
        return "CLEAR_WATER"
    if ndvi >= config.NDVI_ORGANIC_THRESHOLD:
        return "NATURAL_ORGANIC"
    if fdi >= config.FDI_DENSE_THRESHOLD:
        return "DENSE_DEBRIS_ACCUMULATION"
    return "SCATTERED_DEBRIS"


def calculate_dsi(
    class_counts: Dict[str, int],
    total_water_pixels: int,
    custom_area_factor: Optional[float] = None
) -> Tuple[float, AlertLevel, float, List[DebrisClassDetail]]:
    """
    Calculates Debris Severity Index (0 - 10) and AlertLevel:
    DSI = min(10.0, sum(class_weight * class_score) * area_factor * 10)

    Alert levels:
      < 2.0  -> CLEAR
      2.0 - <5.0 -> ADVISORY
      5.0 - <8.0 -> WARNING
      >= 8.0 -> CRITICAL
    """
    if total_water_pixels <= 0:
        return 0.0, AlertLevel.CLEAR, 0.0, []

    flagged_pixels = (
        class_counts.get("NATURAL_ORGANIC", 0)
        + class_counts.get("SCATTERED_DEBRIS", 0)
        + class_counts.get("DENSE_DEBRIS_ACCUMULATION", 0)
    )
    area_frac = flagged_pixels / float(total_water_pixels)

    if custom_area_factor is not None:
        area_factor = custom_area_factor
    else:
        # Area factor scales with coverage: non-linear scaling up to 1.0
        # E.g., 2% of water covered by debris is already an intense accumulation event
        area_factor = min(1.0, math.sqrt(area_frac * 50.0))

    class_details: List[DebrisClassDetail] = []
    weighted_score_sum = 0.0

    for cls_name, weight in config.DEBRIS_CLASS_WEIGHTS.items():
        count = class_counts.get(cls_name, 0)
        score = (count / float(flagged_pixels)) if flagged_pixels > 0 else 0.0
        weighted_score_sum += weight * score

        class_details.append(DebrisClassDetail(
            class_name=cls_name,
            pixel_count=count,
            area_sqm=round(count * config.PIXEL_AREA_SQM, 1),
            class_score=round(score, 4),
            class_weight=weight,
        ))

    raw_dsi = weighted_score_sum * area_factor * 10.0
    dsi = round(min(10.0, max(0.0, raw_dsi)), 2)

    # Threshold edge checks: exactly 2.0 -> ADVISORY, 5.0 -> WARNING, 8.0 -> CRITICAL
    if dsi < config.DSI_CLEAR_THRESHOLD:
        alert = AlertLevel.CLEAR
    elif dsi < config.DSI_ADVISORY_THRESHOLD:
        alert = AlertLevel.ADVISORY
    elif dsi < config.DSI_WARNING_THRESHOLD:
        alert = AlertLevel.WARNING
    else:
        alert = AlertLevel.CRITICAL

    return dsi, alert, area_frac, class_details


def compute_drift_and_eta(
    current_velocity_ms: Optional[float],
    current_direction_deg: Optional[float],
    wind_speed_kmh: Optional[float],
    wind_direction_from_deg: Optional[float],
    distance_to_shore_km: float,
    coastline_normal_azimuth_deg: float = 90.0,  # For Western coast of India (Kerala), shore is to the East (~90 deg)
) -> DriftVector:
    """
    Computes total drift vector:
    Drift = ocean current vector + 0.03 * wind vector
    Wind direction given as 'from', so wind travel direction = (wind_direction_from + 180) % 360.

    ETA = distance_to_shore / drift_speed_component_toward_shore.
    If drifting away from shore, ETA is None and moving_away_from_shore = True.
    """
    # Current vector components (m/s)
    c_speed = current_velocity_ms if current_velocity_ms is not None else 0.0
    c_dir_rad = math.radians(current_direction_deg if current_direction_deg is not None else 0.0)
    c_u = c_speed * math.sin(c_dir_rad)  # East component
    c_v = c_speed * math.cos(c_dir_rad)  # North component

    # Wind vector components (m/s)
    w_speed_ms = (wind_speed_kmh / 3.6) if wind_speed_kmh is not None else 0.0
    # Convert 'wind from' to 'wind towards'
    w_toward_deg = ((wind_direction_from_deg if wind_direction_from_deg is not None else 0.0) + 180.0) % 360.0
    w_dir_rad = math.radians(w_toward_deg)
    w_u = (w_speed_ms * config.WIND_DRIFT_FACTOR) * math.sin(w_dir_rad)
    w_v = (w_speed_ms * config.WIND_DRIFT_FACTOR) * math.cos(w_dir_rad)

    # Combined drift vector
    total_u = c_u + w_u
    total_v = c_v + w_v
    total_speed_ms = math.hypot(total_u, total_v)
    total_direction_deg = (math.degrees(math.atan2(total_u, total_v)) + 360.0) % 360.0

    # Project drift velocity onto shoreline normal (towards land)
    # E.g. for Kerala coast, normal azimuth pointing inland is ~90 deg East
    normal_rad = math.radians(coastline_normal_azimuth_deg)
    # Dot product with inland unit vector (sin(normal), cos(normal))
    speed_toward_shore_ms = total_u * math.sin(normal_rad) + total_v * math.cos(normal_rad)

    moving_away = speed_toward_shore_ms <= 0.01  # Less than 1 cm/s towards land
    eta_hours: Optional[float] = None

    if not moving_away and speed_toward_shore_ms > 0.0:
        speed_kmh = speed_toward_shore_ms * 3.6
        if speed_kmh > 0.001:
            eta_hours = round(distance_to_shore_km / speed_kmh, 1)

    if moving_away:
        desc = (
            f"Drift vector {round(total_speed_ms, 2)} m/s at {round(total_direction_deg)}° "
            f"is moving parallel to or offshore away from coastline."
        )
    else:
        desc = (
            f"Drift vector {round(total_speed_ms, 2)} m/s at {round(total_direction_deg)}° "
            f"heading towards shoreline ({round(speed_toward_shore_ms * 3.6, 2)} km/h onshore component). "
            f"Estimated landfall in ~{eta_hours} hours."
        )

    return DriftVector(
        speed_ms=round(total_speed_ms, 3),
        direction_deg=round(total_direction_deg, 1),
        shore_distance_km=round(distance_to_shore_km, 2),
        eta_hours=eta_hours,
        moving_away_from_shore=moving_away,
        description=desc,
    )
