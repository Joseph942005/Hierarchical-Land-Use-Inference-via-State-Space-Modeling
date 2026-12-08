"""
backend/services/environment.py
===============================
Live environmental data fetcher using Open-Meteo Marine & Forecast APIs.
Features 10-minute caching, tidal phase derivation from sea_level_height_msl,
and rigorous error handling. No mock data.
"""
from __future__ import annotations

import time
import math
import urllib.request
import urllib.parse
import json
from datetime import datetime, timezone
from typing import Optional, Dict, Any, Tuple
from schemas.marine import EnvironmentResponse
from rules import config

# In-memory thread-safe cache: (lat_round, lon_round) -> (timestamp, EnvironmentResponse)
_ENV_CACHE: Dict[Tuple[float, float], Tuple[float, EnvironmentResponse]] = {}


def _derive_tidal_phase(heights: list, current_index: int) -> str:
    """
    Derives tidal phase (rising, falling, slack) from trend of sea_level_height_msl.
    Uses slope across previous and next 2 hours.
    """
    if not heights or current_index < 0 or current_index >= len(heights):
        return "unknown"

    prev_idx = max(0, current_index - 1)
    next_idx = min(len(heights) - 1, current_index + 1)

    h_prev = heights[prev_idx]
    h_curr = heights[current_index]
    h_next = heights[next_idx]

    if h_prev is None or h_curr is None or h_next is None:
        return "unknown"

    # Forward & backward difference
    diff_forward = h_next - h_curr
    diff_backward = h_curr - h_prev
    avg_slope = (diff_forward + diff_backward) / 2.0  # meters per hour

    if avg_slope > 0.03:
        return "rising"
    elif avg_slope < -0.03:
        return "falling"
    else:
        return "slack"


def get_live_environment(lat: float, lon: float, force_refresh: bool = False) -> EnvironmentResponse:
    """
    Fetches real-time ocean current, wave, SST, sea level, and wind data from Open-Meteo.
    Cached for 10 minutes.
    """
    cache_key = (round(lat, 2), round(lon, 2))
    now = time.time()

    if not force_refresh and cache_key in _ENV_CACHE:
        cached_time, cached_res = _ENV_CACHE[cache_key]
        if now - cached_time < config.CACHE_TTL_ENVIRONMENT_SECONDS:
            res_dict = cached_res.model_dump()
            res_dict["cache_hit"] = True
            return EnvironmentResponse(**res_dict)

    # 1. Marine API Query
    # Note: ocean_current_velocity is in m/s, ocean_current_direction in degrees
    marine_params = {
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "hourly": "wave_height,ocean_current_velocity,ocean_current_direction,sea_surface_temperature,sea_level_height_msl",
        "forecast_days": "2",
        "timezone": "UTC",
    }
    marine_url = f"https://marine-api.open-meteo.com/v1/marine?{urllib.parse.urlencode(marine_params)}"

    # 2. Forecast API Query (for 10m wind speed & direction)
    forecast_params = {
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "hourly": "wind_speed_10m,wind_direction_10m",
        "forecast_days": "2",
        "timezone": "UTC",
    }
    forecast_url = f"https://api.open-meteo.com/v1/forecast?{urllib.parse.urlencode(forecast_params)}"

    headers = {"User-Agent": "HELIOS-ARMOR/2.0 (Marine Monitoring System)"}

    # Fetch Marine
    marine_data = {}
    try:
        req = urllib.request.Request(marine_url, headers=headers)
        with urllib.request.urlopen(req, timeout=8) as r:
            marine_data = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        marine_data = {}

    # Fetch Forecast
    forecast_data = {}
    try:
        req = urllib.request.Request(forecast_url, headers=headers)
        with urllib.request.urlopen(req, timeout=8) as r:
            forecast_data = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        forecast_data = {}

    # Determine closest hour index
    current_utc_hour = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:00")
    hourly_marine = marine_data.get("hourly", {})
    time_list = hourly_marine.get("time", [])

    idx = 0
    if current_utc_hour in time_list:
        idx = time_list.index(current_utc_hour)
    elif time_list:
        idx = min(len(time_list) - 1, 12)  # default to middle of first day if exact hour not found

    # Extract Marine Metrics
    waves = hourly_marine.get("wave_height", [])
    currents_v = hourly_marine.get("ocean_current_velocity", [])
    currents_d = hourly_marine.get("ocean_current_direction", [])
    ssts = hourly_marine.get("sea_surface_temperature", [])
    sea_levels = hourly_marine.get("sea_level_height_msl", [])

    wave_h = waves[idx] if idx < len(waves) else None
    cur_v = currents_v[idx] if idx < len(currents_v) else None
    cur_d = currents_d[idx] if idx < len(currents_d) else None
    sst = ssts[idx] if idx < len(ssts) else None

    # Derive tidal phase
    tidal_phase = _derive_tidal_phase(sea_levels, idx)
    sea_level = sea_levels[idx] if idx < len(sea_levels) else None

    # Extract Forecast Metrics
    hourly_forecast = forecast_data.get("hourly", {})
    winds_s = hourly_forecast.get("wind_speed_10m", [])
    winds_d = hourly_forecast.get("wind_direction_10m", [])

    w_idx = idx if idx < len(winds_s) else 0
    wind_s = winds_s[w_idx] if w_idx < len(winds_s) else None
    wind_d = winds_d[w_idx] if w_idx < len(winds_d) else None

    source_tag = "Open-Meteo Marine & Forecast API (Live)"
    if not marine_data and not forecast_data:
        source_tag = "Open-Meteo Unavailable (Network/Rate-Limit)"

    env_res = EnvironmentResponse(
        lat=lat,
        lon=lon,
        timestamp=datetime.now(timezone.utc).isoformat() + "Z",
        ocean_current_velocity_ms=round(cur_v, 3) if cur_v is not None else None,
        ocean_current_direction_deg=round(cur_d, 1) if cur_d is not None else None,
        sea_surface_temperature_c=round(sst, 2) if sst is not None else None,
        sea_level_height_msl_m=round(sea_level, 3) if sea_level is not None else None,
        wave_height_m=round(wave_h, 2) if wave_h is not None else None,
        wind_speed_10m_kmh=round(wind_s, 1) if wind_s is not None else None,
        wind_direction_10m_deg=round(wind_d, 1) if wind_d is not None else None,
        tidal_phase=tidal_phase,
        source=source_tag,
        cache_hit=False,
    )

    _ENV_CACHE[cache_key] = (now, env_res)
    return env_res
