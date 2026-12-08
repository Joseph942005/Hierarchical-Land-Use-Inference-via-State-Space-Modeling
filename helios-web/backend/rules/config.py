"""
backend/rules/config.py
=======================
Central repository of all weights, thresholds, formulas, and scientific constants
for Marine Monitoring (Floating Debris & HAB Water Quality).
"""
import os
from typing import Dict

# ---------------------------------------------------------------------------
# GENERAL DEFAULTS & ENV
# ---------------------------------------------------------------------------
DEFAULT_REGION_NAME = os.environ.get("DEFAULT_REGION_NAME", "Kerala Offshore Coastal Shelf")
DEFAULT_BBOX_MIN_LON = float(os.environ.get("DEFAULT_BBOX_MIN_LON", "76.10"))
DEFAULT_BBOX_MIN_LAT = float(os.environ.get("DEFAULT_BBOX_MIN_LAT", "9.80"))
DEFAULT_BBOX_MAX_LON = float(os.environ.get("DEFAULT_BBOX_MAX_LON", "76.30"))
DEFAULT_BBOX_MAX_LAT = float(os.environ.get("DEFAULT_BBOX_MAX_LAT", "10.00"))

DEFAULT_MAX_CLOUD_COVER = float(os.environ.get("MAX_CLOUD_COVER", "45.0"))
STAC_API_URL = os.environ.get("STAC_API_URL", "https://planetarycomputer.microsoft.com/api/stac/v1")
STAC_COLLECTION = os.environ.get("STAC_COLLECTION", "sentinel-2-l2a")

CACHE_TTL_ENVIRONMENT_SECONDS = int(os.environ.get("CACHE_TTL_ENV_SEC", "600"))  # 10 min

# ---------------------------------------------------------------------------
# SATELLITE BANDS & WATER MASK (Sentinel-2 L2A SCL)
# ---------------------------------------------------------------------------
# SCL (Scene Classification Layer) values:
# 6: Water
# 3: Cloud shadow, 8: Cloud medium prob, 9: Cloud high prob, 10: Thin cirrus, 11: Snow
SCL_WATER_VALUE = 6
SCL_CLOUD_SHADOW = 3
SCL_CLOUD_MEDIUM = 8
SCL_CLOUD_HIGH = 9
SCL_CIRRUS = 10
SCL_SNOW = 11
SCL_INVALID_MASK = {SCL_CLOUD_SHADOW, SCL_CLOUD_MEDIUM, SCL_CLOUD_HIGH, SCL_CIRRUS, SCL_SNOW, 0}

PIXEL_RESOLUTION_M = 10.0
PIXEL_AREA_SQM = PIXEL_RESOLUTION_M * PIXEL_RESOLUTION_M  # 100 sq m per 10m Sentinel-2 pixel

# ---------------------------------------------------------------------------
# DEBRIS CLASSIFICATION & DSI CONFIGURATION
# ---------------------------------------------------------------------------
DEBRIS_CLASS_WEIGHTS: Dict[str, float] = {
    "CLEAR_WATER": 0.0,
    "NATURAL_ORGANIC": 0.2,
    "SCATTERED_DEBRIS": 0.6,
    "DENSE_DEBRIS_ACCUMULATION": 1.0,
}

# Spectral thresholds for Floating Debris Index (FDI) & NDVI
# FDI = NIR - (RE2 + (SWIR1 - RE2) * (lambda_NIR - lambda_RE2) / (lambda_SWIR1 - lambda_RE2))
# For Sentinel-2: NIR=B08 (842nm), RE2=B06 (740nm), SWIR1=B11 (1610nm)
# Bi = B08, B_re2 = B06, B_swir = B11
LAMBDA_NIR = 842.0
LAMBDA_RE2 = 740.0
LAMBDA_SWIR1 = 1610.0
FDI_SLOPE = (LAMBDA_NIR - LAMBDA_RE2) / (LAMBDA_SWIR1 - LAMBDA_RE2)  # ~0.1172

FDI_DEBRIS_THRESHOLD = 0.012     # Pixels with FDI > 0.012 indicate floating anomalous material
NDVI_ORGANIC_THRESHOLD = 0.25   # If FDI > threshold and NDVI > 0.25 -> vegetation / sargassum / organic
FDI_DENSE_THRESHOLD = 0.035     # High anomalous reflectance -> dense accumulation

# Debris Severity Index (DSI) Alert Thresholds
DSI_CLEAR_THRESHOLD = 2.0
DSI_ADVISORY_THRESHOLD = 5.0
DSI_WARNING_THRESHOLD = 8.0

# ---------------------------------------------------------------------------
# DRIFT & TRANSPORT CONFIGURATION
# ---------------------------------------------------------------------------
WIND_DRIFT_FACTOR = 0.03  # 3% of 10m wind vector added to surface current
KNOTS_TO_MS = 0.514444
MS_TO_KNOTS = 1.94384

# ---------------------------------------------------------------------------
# HARMFUL ALGAL BLOOM (HAB) & WATER QUALITY CONFIGURATION
# ---------------------------------------------------------------------------
# NDCI = (B05 - B04) / (B05 + B04) [Red-edge B05 ~ 705nm, Red B04 ~ 665nm]
NDCI_THRESHOLDS = {
    "NORMAL": 0.0,
    "LOW_RISK": 0.15,
    "MODERATE_BLOOM": 0.35,
    "CRITICAL_HAB": 1.0,
}

# Empirical Chlorophyll-a relationship: Mishra & Mishra (2012)
# Chl-a (mg/m³) = a + b * NDCI + c * NDCI^2
CHLA_COEFF_A = 14.039
CHLA_COEFF_B = 86.11
CHLA_COEFF_C = 194.325

CHLA_THRESHOLDS_MG_M3 = {
    "NORMAL": 8.0,
    "LOW_RISK": 20.0,
    "MODERATE_BLOOM": 50.0,
    "CRITICAL_HAB": 500.0,
}

# Environmental Escalation Factors
STAGNANT_CURRENT_THRESHOLD_MS = 0.2 * KNOTS_TO_MS  # < 0.2 knots (~0.103 m/s)
WARM_WATER_THRESHOLD_C = 24.0                     # > 24.0 °C
HIGH_OFFSHORE_DISPERSION_THRESHOLD_MS = 1.5 * KNOTS_TO_MS  # > 1.5 knots (~0.772 m/s)

# ---------------------------------------------------------------------------
# LIMITATIONS & DISCLAIMERS
# ---------------------------------------------------------------------------
LIMITATION_DEBRIS = (
    "At 10m Sentinel-2 spatial resolution, only aggregated floating patches and debris rafts "
    "are detectable. Single submerged items or ghost nets cannot be distinguished at this resolution."
)
LIMITATION_HAB = (
    "Chlorophyll-a and NDCI values are satellite-derived empirical optical estimates. "
    "Field sampling and species microscopical assay are mandatory to confirm toxicity or specific microalgae species."
)
