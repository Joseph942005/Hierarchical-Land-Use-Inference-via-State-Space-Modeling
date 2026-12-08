"""
backend/api/v1/marine.py
========================
FastAPI route handlers for Marine Monitoring:
- Live Environment
- Floating Debris Analysis
- HAB & Water Quality Analysis
- SQLite Persistence & History
- Operator Review Workflow (Approve/Dismiss for CRITICAL alerts)
"""
from __future__ import annotations

import os
import sqlite3
import uuid
import json
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any

from fastapi import APIRouter, HTTPException, Query, Depends
from schemas.marine import (
    LocationAnalysisRequest,
    EnvironmentResponse,
    DebrisAnalysisResponse,
    HABAnalysisResponse,
    ReviewActionRequest,
    AlertLevel,
    ReviewStatus,
    BoundingBox,
    KeralaShorelineSummaryResponse,
)
from services.environment import get_live_environment
from services.satellite import analyze_floating_debris, analyze_hab_water_quality
from services.coastal_retreat import get_kerala_coastal_retreat_summary
from llm.narrative import generate_narrative

router = APIRouter(prefix="/api/v1/marine", tags=["Marine Monitoring"])

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "marine_analyses.db")


def _get_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _init_db():
    with _get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS marine_analyses (
                analysis_id TEXT PRIMARY KEY,
                feature_type TEXT NOT NULL,
                created_at TEXT NOT NULL,
                alert_level TEXT NOT NULL,
                review_status TEXT,
                bbox_json TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                reviewer TEXT,
                review_notes TEXT,
                reviewed_at TEXT
            )
        """)
        conn.commit()


_init_db()


def _persist_analysis(
    analysis_id: str,
    feature_type: str,
    alert_level: str,
    review_status: Optional[str],
    bbox: BoundingBox,
    payload: Dict[str, Any],
):
    with _get_db() as conn:
        conn.execute("""
            INSERT OR REPLACE INTO marine_analyses (
                analysis_id, feature_type, created_at, alert_level,
                review_status, bbox_json, payload_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            analysis_id,
            feature_type,
            datetime.now(timezone.utc).isoformat() + "Z",
            alert_level,
            review_status,
            json.dumps(bbox.model_dump()),
            json.dumps(payload, default=str),
        ))
        conn.commit()


# ---------------------------------------------------------------------------
# ENDPOINTS
# ---------------------------------------------------------------------------

@router.get("/environment", response_model=EnvironmentResponse)
def get_environment(
    lat: float = Query(9.802, ge=-90.0, le=90.0, description="Latitude (default: Chellanam/Kerala coast)"),
    lon: float = Query(76.281, ge=-180.0, le=180.0, description="Longitude (default: Chellanam/Kerala coast)"),
    refresh: bool = Query(False, description="Force bypass 10m cache"),
):
    """
    Live environmental telemetry from Open-Meteo Marine & Forecast API.
    Derives wave height, current velocity/direction, SST, sea level MSL, wind, and tidal phase.
    """
    try:
        return get_live_environment(lat=lat, lon=lon, force_refresh=refresh)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to fetch live environment: {exc}")


@router.post("/debris/analyze", response_model=DebrisAnalysisResponse)
def analyze_debris(req: LocationAnalysisRequest):
    """
    Floating Debris Monitor:
    Queries Sentinel-2 L2A via Planetary Computer STAC, applies SCL water mask,
    computes FDI & NDVI, calculates pure deterministic DSI (0-10) and Alert Level,
    computes drift trajectory and shoreline ETA, synthesizes dispatch narrative,
    and persists record into SQLite.
    """
    bbox = req.get_effective_bbox()
    center_lat = (bbox.min_lat + bbox.max_lat) / 2.0
    center_lon = (bbox.min_lon + bbox.max_lon) / 2.0

    # 1. Fetch live environment for drift vector
    env = get_live_environment(lat=center_lat, lon=center_lon)

    # 2. Sentinel-2 processing
    max_cloud = req.max_cloud_cover_pct or 40.0
    raw_res = analyze_floating_debris(
        bbox=bbox,
        max_cloud_cover_pct=max_cloud,
        current_velocity_ms=env.ocean_current_velocity_ms,
        current_direction_deg=env.ocean_current_direction_deg,
        wind_speed_kmh=env.wind_speed_10m_kmh,
        wind_direction_from_deg=env.wind_direction_10m_deg,
    )

    analysis_id = f"deb_{uuid.uuid4().hex[:12]}"
    now_ts = datetime.now(timezone.utc).isoformat() + "Z"

    # 3. LLM narrative generation
    narrative = generate_narrative("debris", raw_res)

    alert_lvl = raw_res["alert_level"]
    # CRITICAL results are stored with review_status 'pending_review'
    review_status = ReviewStatus.PENDING_REVIEW if alert_lvl == AlertLevel.CRITICAL else None

    response_data = {
        "analysis_id": analysis_id,
        "timestamp": now_ts,
        "bbox": bbox,
        "scene_id": raw_res["scene_id"],
        "scene_datetime": raw_res["scene_datetime"],
        "cloud_cover_pct": raw_res["cloud_cover_pct"],
        "data_quality": raw_res["data_quality"],
        "status": raw_res["status"],
        "reason": raw_res["reason"],
        "inputs_used": raw_res["inputs_used"],
        "total_water_pixels": raw_res["total_water_pixels"],
        "flagged_debris_pixels": raw_res["flagged_debris_pixels"],
        "area_frac": raw_res["area_frac"],
        "estimated_area_sqm": raw_res["estimated_area_sqm"],
        "patch_count": raw_res["patch_count"],
        "largest_patch_sqm": raw_res["largest_patch_sqm"],
        "dsi": raw_res["dsi"],
        "alert_level": alert_lvl,
        "classes_detected": raw_res["classes_detected"],
        "drift": raw_res["drift"],
        "vision_model_comparison": raw_res["vision_model_comparison"],
        "dispatch_instructions": narrative["dispatch_instructions"],
        "recommended_mitigation": narrative["recommended_mitigation"],
        "tidal_transport_note": narrative["tidal_transport_note"],
        "limitations": raw_res["limitations"],
        "review_status": review_status,
    }

    # 4. Persist in SQLite
    _persist_analysis(
        analysis_id=analysis_id,
        feature_type="debris",
        alert_level=alert_lvl.value if hasattr(alert_lvl, "value") else str(alert_lvl),
        review_status=review_status.value if review_status else None,
        bbox=bbox,
        payload=response_data,
    )

    return DebrisAnalysisResponse(**response_data)


@router.post("/hab/analyze", response_model=HABAnalysisResponse)
def analyze_hab(req: LocationAnalysisRequest):
    """
    Harmful Algal Bloom (HAB) & Water Quality Monitor:
    Queries Sentinel-2 L2A red & red-edge bands, computes NDCI & empirical Chlorophyll-a,
    determines multi-tier ranking with environmental escalation (stagnant flow & warm water),
    derives aquaculture & public health ratings, synthesizes narrative, and persists in SQLite.
    """
    bbox = req.get_effective_bbox()
    center_lat = (bbox.min_lat + bbox.max_lat) / 2.0
    center_lon = (bbox.min_lon + bbox.max_lon) / 2.0

    # 1. Fetch live environment
    env = get_live_environment(lat=center_lat, lon=center_lon)

    # 2. Sentinel-2 processing
    max_cloud = req.max_cloud_cover_pct or 40.0
    raw_res = analyze_hab_water_quality(
        bbox=bbox,
        max_cloud_cover_pct=max_cloud,
        current_velocity_ms=env.ocean_current_velocity_ms,
        current_direction_deg=env.ocean_current_direction_deg,
        sst_c=env.sea_surface_temperature_c,
        wind_speed_kmh=env.wind_speed_10m_kmh,
        wind_direction_from_deg=env.wind_direction_10m_deg,
        user_points_of_interest=req.user_points_of_interest,
    )

    analysis_id = f"hab_{uuid.uuid4().hex[:12]}"
    now_ts = datetime.now(timezone.utc).isoformat() + "Z"

    # 3. LLM narrative generation
    narrative = generate_narrative("hab", raw_res)

    alert_lvl = raw_res["alert_level"]
    review_status = ReviewStatus.PENDING_REVIEW if alert_lvl == AlertLevel.CRITICAL else None

    response_data = {
        "analysis_id": analysis_id,
        "timestamp": now_ts,
        "bbox": bbox,
        "scene_id": raw_res["scene_id"],
        "scene_datetime": raw_res["scene_datetime"],
        "cloud_cover_pct": raw_res["cloud_cover_pct"],
        "data_quality": raw_res["data_quality"],
        "status": raw_res["status"],
        "reason": raw_res["reason"],
        "inputs_used": raw_res["inputs_used"],
        "total_water_pixels": raw_res["total_water_pixels"],
        "ndci_mean": raw_res["ndci_mean"],
        "ndci_tier": raw_res["ndci_tier"],
        "chlorophyll_a_mg_m3": raw_res["chlorophyll_a_mg_m3"],
        "chlorophyll_tier": raw_res["chlorophyll_tier"],
        "final_tier": raw_res["final_tier"],
        "alert_level": alert_lvl,
        "escalated_by_environment": raw_res["escalated_by_environment"],
        "tags": raw_res["tags"],
        "aquaculture_impact_rating": raw_res["aquaculture_impact_rating"],
        "public_health_risk": raw_res["public_health_risk"],
        "anoxia_depletion_threat": raw_res["anoxia_depletion_threat"],
        "dispersion_trend": raw_res["dispersion_trend"],
        "drift": raw_res["drift"],
        "dispatch_instructions": narrative["dispatch_instructions"],
        "recommended_mitigation": narrative["recommended_mitigation"],
        "tidal_transport_note": narrative["tidal_transport_note"],
        "limitations": raw_res["limitations"],
        "review_status": review_status,
    }

    # 4. Persist in SQLite
    _persist_analysis(
        analysis_id=analysis_id,
        feature_type="hab",
        alert_level=alert_lvl.value if hasattr(alert_lvl, "value") else str(alert_lvl),
        review_status=review_status.value if review_status else None,
        bbox=bbox,
        payload=response_data,
    )

    return HABAnalysisResponse(**response_data)


@router.get("/history")
def get_history(limit: int = Query(25, ge=1, le=100)):
    """
    Returns audit history of past analyses persisted in SQLite.
    Includes review status for operator oversight.
    """
    with _get_db() as conn:
        cursor = conn.execute("""
            SELECT analysis_id, feature_type, created_at, alert_level,
                   review_status, bbox_json, payload_json, reviewer, review_notes, reviewed_at
            FROM marine_analyses
            ORDER BY created_at DESC
            LIMIT ?
        """, (limit,))
        rows = cursor.fetchall()

    results = []
    for r in rows:
        payload = json.loads(r["payload_json"])
        results.append({
            "analysis_id": r["analysis_id"],
            "feature_type": r["feature_type"],
            "created_at": r["created_at"],
            "alert_level": r["alert_level"],
            "review_status": r["review_status"],
            "reviewer": r["reviewer"],
            "review_notes": r["review_notes"],
            "reviewed_at": r["reviewed_at"],
            "summary": {
                "scene_datetime": payload.get("scene_datetime"),
                "cloud_cover_pct": payload.get("cloud_cover_pct"),
                "data_quality": payload.get("data_quality"),
                "status": payload.get("status"),
                "dsi": payload.get("dsi"),
                "final_tier": payload.get("final_tier"),
                "dispatch_instructions": payload.get("dispatch_instructions"),
            }
        })
    return {"total": len(results), "analyses": results}


@router.post("/review/{analysis_id}")
def review_analysis(analysis_id: str, action_req: ReviewActionRequest):
    """
    Action endpoint to approve or dismiss CRITICAL items. Never auto-dispatches.
    """
    new_status = ReviewStatus.APPROVED if action_req.action == "approve" else ReviewStatus.DISMISSED
    now_ts = datetime.now(timezone.utc).isoformat() + "Z"

    with _get_db() as conn:
        cursor = conn.execute("SELECT analysis_id, payload_json FROM marine_analyses WHERE analysis_id = ?", (analysis_id,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Analysis ID {analysis_id} not found")

        payload = json.loads(row["payload_json"])
        payload["review_status"] = new_status.value

        conn.execute("""
            UPDATE marine_analyses
            SET review_status = ?, reviewer = ?, review_notes = ?, reviewed_at = ?, payload_json = ?
            WHERE analysis_id = ?
        """, (new_status.value, action_req.reviewer, action_req.notes, now_ts, json.dumps(payload), analysis_id))
        conn.commit()

    return {
        "status": "success",
        "analysis_id": analysis_id,
        "review_status": new_status.value,
        "reviewer": action_req.reviewer,
        "reviewed_at": now_ts,
    }


@router.get("/shoreline/kerala-summary", response_model=KeralaShorelineSummaryResponse)
def get_coastal_retreat_summary(
    newer_year: int = Query(2026, ge=2016, le=2030, description="Most recent year (e.g. 2026)"),
    older_year: int = Query(2025, ge=2015, le=2029, description="Immediately preceding year (must be newer_year - 1)"),
    refresh: bool = Query(False, description="Bypass cache and force re-processing"),
):
    """
    Kerala Coastal Retreat & Shoreline Change Analysis:
    Covers all 9 coastal districts using real Sentinel-2 L2A optical bands (NDWI).
    Enforces strict data integrity:
    - Exactly one year apart (newer_year - older_year == 1)
    - Zero mock/placeholder data
    - Real geodesic shoreline distance via Haversine methodology
    - Spatial land-to-sea conversion area
    - Tide validation and warnings via Open-Meteo
    - Length-weighted statewide retreat rate aggregation
    - Explicit reporting of valid vs excluded districts
    """
    if newer_year - older_year != 1:
        raise HTTPException(
            status_code=400,
            detail=f"Comparison must be exactly one year apart. Got {newer_year} vs {older_year}.",
        )

    try:
        return get_kerala_coastal_retreat_summary(
            newer_year=newer_year,
            older_year=older_year,
            force_refresh=refresh,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Coastal retreat processing error: {exc}")


@router.get("/location-lookup")
def get_location_lookup(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
):
    """
    Resolves the nearest coastal sector, district, and distance to coast for coordinates.
    Includes the specific coastal retreat comparison for that location's district.
    """
    try:
        from services.coastal_retreat import lookup_coastal_sector
        return lookup_coastal_sector(lat=lat, lon=lon)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Location lookup error: {exc}")


@router.get("/shoreline/timeline")
def get_shoreline_timeline(
    district: str = Query("Ernakulam", description="District name (e.g. Ernakulam, Alappuzha)"),
    refresh: bool = Query(False, description="Force re-extraction of Sentinel-2 observations"),
):
    """
    Returns 5-year historical timeline (2022 to 2026) for a coastal district:
    Year-over-year retreat, cumulative area lost, and real historical shoreline vectors.
    """
    try:
        from services.coastal_retreat import get_district_5year_timeline
        return get_district_5year_timeline(district_name=district, force_refresh=refresh)
    except ValueError as val_err:
        raise HTTPException(status_code=404, detail=str(val_err))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Timeline error: {exc}")


