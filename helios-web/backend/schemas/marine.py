"""
backend/schemas/marine.py
=========================
Pydantic data contracts for Marine Monitoring (Floating Debris & HAB).
Strict type annotations and validation.
"""
from __future__ import annotations

from enum import Enum
from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator


class AlertLevel(str, Enum):
    CLEAR = "CLEAR"
    ADVISORY = "ADVISORY"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class ReviewStatus(str, Enum):
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    DISMISSED = "dismissed"


class HABTier(str, Enum):
    NORMAL = "NORMAL"
    LOW_RISK = "LOW_RISK"
    MODERATE_BLOOM = "MODERATE_BLOOM"
    CRITICAL_HAB = "CRITICAL_HAB"


class BoundingBox(BaseModel):
    min_lon: float = Field(..., ge=-180.0, le=180.0)
    min_lat: float = Field(..., ge=-90.0, le=90.0)
    max_lon: float = Field(..., ge=-180.0, le=180.0)
    max_lat: float = Field(..., ge=-90.0, le=90.0)

    @field_validator("max_lon")
    @classmethod
    def check_lon_order(cls, v, info):
        min_lon = info.data.get("min_lon")
        if min_lon is not None and v <= min_lon:
            raise ValueError("max_lon must be greater than min_lon")
        return v

    @field_validator("max_lat")
    @classmethod
    def check_lat_order(cls, v, info):
        min_lat = info.data.get("min_lat")
        if min_lat is not None and v <= min_lat:
            raise ValueError("max_lat must be greater than min_lat")
        return v


class LocationAnalysisRequest(BaseModel):
    bbox: Optional[BoundingBox] = None
    lat: Optional[float] = Field(None, ge=-90.0, le=90.0)
    lon: Optional[float] = Field(None, ge=-180.0, le=180.0)
    radius_km: Optional[float] = Field(5.0, ge=0.5, le=50.0)
    max_cloud_cover_pct: Optional[float] = Field(40.0, ge=0.0, le=100.0)
    user_points_of_interest: Optional[List[Dict[str, Any]]] = None

    def get_effective_bbox(self) -> BoundingBox:
        if self.bbox is not None:
            return self.bbox
        if self.lat is not None and self.lon is not None:
            # Approximate degrees for radius_km (1 deg lat ~ 111km, 1 deg lon ~ 111*cos(lat)km)
            import math
            deg_lat = self.radius_km / 111.0
            cos_lat = max(0.1, math.cos(math.radians(self.lat)))
            deg_lon = self.radius_km / (111.0 * cos_lat)
            return BoundingBox(
                min_lon=round(self.lon - deg_lon, 4),
                min_lat=round(self.lat - deg_lat, 4),
                max_lon=round(self.lon + deg_lon, 4),
                max_lat=round(self.lat + deg_lat, 4),
            )
        # Default fallback to Kerala Offshore Coastal Shelf (Chellanam/Kochi)
        return BoundingBox(min_lon=76.10, min_lat=9.80, max_lon=76.30, max_lat=10.00)


class EnvironmentResponse(BaseModel):
    lat: float
    lon: float
    timestamp: str
    ocean_current_velocity_ms: Optional[float]
    ocean_current_direction_deg: Optional[float]
    sea_surface_temperature_c: Optional[float]
    sea_level_height_msl_m: Optional[float]
    wave_height_m: Optional[float]
    wind_speed_10m_kmh: Optional[float]
    wind_direction_10m_deg: Optional[float]
    tidal_phase: str  # "rising", "falling", "slack", or "unknown"
    source: str
    cache_hit: bool = False


class DriftVector(BaseModel):
    speed_ms: float
    direction_deg: float
    shore_distance_km: float
    eta_hours: Optional[float]
    moving_away_from_shore: bool
    description: str


class DebrisClassDetail(BaseModel):
    class_name: str
    pixel_count: int
    area_sqm: float
    class_score: float
    class_weight: float


class DebrisAnalysisResponse(BaseModel):
    analysis_id: str
    timestamp: str
    bbox: BoundingBox
    scene_id: Optional[str]
    scene_datetime: Optional[str]
    cloud_cover_pct: Optional[float]
    data_quality: float  # 0.0 to 1.0
    status: str  # "success" or "insufficient_data"
    reason: Optional[str] = None
    inputs_used: List[str]

    # Computed Pure Values
    total_water_pixels: int
    flagged_debris_pixels: int
    area_frac: float
    estimated_area_sqm: float
    patch_count: int
    largest_patch_sqm: float
    dsi: float  # Debris Severity Index (0 - 10)
    alert_level: AlertLevel
    classes_detected: List[DebrisClassDetail]
    drift: Optional[DriftVector] = None
    vision_model_comparison: Optional[Dict[str, Any]] = None

    # Text Fields (LLM-generated with strict template fallback)
    dispatch_instructions: str
    recommended_mitigation: str
    tidal_transport_note: str

    # Limitations & Review
    limitations: str
    review_status: Optional[ReviewStatus] = None


class HABAnalysisResponse(BaseModel):
    analysis_id: str
    timestamp: str
    bbox: BoundingBox
    scene_id: Optional[str]
    scene_datetime: Optional[str]
    cloud_cover_pct: Optional[float]
    data_quality: float
    status: str
    reason: Optional[str] = None
    inputs_used: List[str]

    # Computed Pure Values
    total_water_pixels: int
    ndci_mean: Optional[float]
    ndci_tier: HABTier
    chlorophyll_a_mg_m3: Optional[float]
    chlorophyll_tier: HABTier
    final_tier: HABTier
    alert_level: AlertLevel
    escalated_by_environment: bool
    tags: List[str]

    # Derived Ecological Ratings
    aquaculture_impact_rating: str
    public_health_risk: str
    anoxia_depletion_threat: str
    dispersion_trend: str
    drift: Optional[DriftVector] = None

    # Text Fields
    dispatch_instructions: str
    recommended_mitigation: str
    tidal_transport_note: str

    # Limitations & Review
    limitations: str
    review_status: Optional[ReviewStatus] = None


class ReviewActionRequest(BaseModel):
    action: str = Field(..., pattern="^(approve|dismiss)$")
    reviewer: Optional[str] = "Operator"
    notes: Optional[str] = None


# ---------------------------------------------------------------------------
# COASTAL RETREAT & SHORELINE CHANGE DATA CONTRACTS
# ---------------------------------------------------------------------------

class DistrictSceneObservation(BaseModel):
    district_name: str
    year: int
    scene_id: Optional[str] = None
    acquisition_datetime: Optional[str] = None
    cloud_cover_percent: Optional[float] = None
    bbox: List[float] = Field(..., description="[min_lon, min_lat, max_lon, max_lat]")
    ndwi_threshold: float = 0.0
    tide_state: str = "unknown"
    sea_level_msl_m: Optional[float] = None
    tide_flag: bool = False
    shoreline_geometry: Optional[Dict[str, Any]] = None
    processing_status: str  # "usable", "no_usable_scene", "insufficient_shoreline", "failed"
    error_reason: Optional[str] = None
    created_at: Optional[str] = None


class DistrictRetreatComparison(BaseModel):
    district_name: str
    reference_area: str
    bbox: List[float]
    older_year: Optional[int] = None
    newer_year: Optional[int] = None
    older_scene_id: Optional[str] = None
    newer_scene_id: Optional[str] = None
    older_acquisition_datetime: Optional[str] = None
    newer_acquisition_datetime: Optional[str] = None
    older_cloud_cover: Optional[float] = None
    newer_cloud_cover: Optional[float] = None
    older_tide_state: Optional[str] = None
    newer_tide_state: Optional[str] = None
    retreat_m: Optional[float] = None
    area_lost_km2: Optional[float] = None
    coastline_length_km: Optional[float] = None
    tide_flag: bool = False
    tide_warning: Optional[str] = None
    status: str  # "VALID_COMPARISON", "NO_USABLE_SCENE", "NO_VALID_COMPARISON", "PROCESSING_FAILED"
    status_message: str
    rank: Optional[int] = None
    older_shoreline_geojson: Optional[Dict[str, Any]] = None
    newer_shoreline_geojson: Optional[Dict[str, Any]] = None
    loss_polygon_geojson: Optional[Dict[str, Any]] = None


class KeralaShorelineSummaryResponse(BaseModel):
    title: str = "KERALA COASTAL RETREAT & SHORELINE CHANGE ANALYSIS"
    statewide_total_area_lost_km2: float
    average_retreat_rate_m_per_km: float
    retreat_rate_formula: str = (
        "Length-weighted rate: sum(retreat_m * coastline_length_km) / sum(coastline_length_km)"
    )
    analysis_month: str = "January"
    years_compared: str
    districts_requested: int = 9
    districts_with_valid_comparison: int
    districts_without_usable_scene: int
    districts_with_tide_warnings: int
    districts_excluded: int
    coverage_ratio: str  # e.g. "9 / 9" or "7 / 9"
    exclusion_statement: str
    ranked_districts: List[DistrictRetreatComparison]
    unranked_districts: List[DistrictRetreatComparison]

