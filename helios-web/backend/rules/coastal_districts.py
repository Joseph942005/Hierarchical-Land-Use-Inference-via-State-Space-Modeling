"""
backend/rules/coastal_districts.py
==================================
Centralized configuration for Kerala's 9 coastal districts and their representative
erosion-relevant coastal bounding boxes for Coastal Retreat & Shoreline Change Analysis.

Geographic Scope:
All 9 coastal districts of Kerala from North to South:
1. Kasaragod
2. Kannur
3. Kozhikode
4. Malappuram
5. Thrissur
6. Ernakulam
7. Alappuzha
8. Kollam
9. Thiruvananthapuram

Each representative bounding box is selected at a documented, high-vulnerability
coastal sector (e.g. chronic erosion hotspots, seawall/groin installations, spit/inlet dynamics)
rather than an arbitrary geographical district center.
"""
from typing import Dict, Any, List

# Target analysis month: January (dry season on the Malabar Coast, minimizing cloud cover)
ANALYSIS_MONTH: int = 1
ANALYSIS_MONTH_NAME: str = "January"

# Scientific thresholds
NDWI_WATER_THRESHOLD: float = 0.0  # McFeeters (1996): NDWI > 0.0 indicates open water
MAX_SCENE_CLOUD_COVER_PCT: float = 35.0
MIN_VALID_WATER_PIXELS: int = 50
MIN_VALID_LAND_PIXELS: int = 50
MIN_SHORELINE_LENGTH_M: float = 200.0

COASTAL_DISTRICTS: Dict[str, Dict[str, Any]] = {
    "Kasaragod": {
        "name": "Kasaragod",
        "bbox": [74.96, 12.36, 75.04, 12.44],  # [min_lon, min_lat, max_lon, max_lat]
        "reference_area": "Bekal / Pallikkara Coastal Stretch",
        "canonical_mgrs_tile": "43PDP",
        "rationale": (
            "Bekal and adjacent Pallikkara coastline features high-energy rocky promontories "
            "interspersed with sandy pocket beaches that experience intense seasonal wave run-up, "
            "cliff undercutting, and documented beach recession during southwest monsoons."
        ),
        "center_lat": 12.40,
        "center_lon": 75.00,
        "nominal_coastline_km": 9.2,
    },
    "Kannur": {
        "name": "Kannur",
        "bbox": [75.40, 11.77, 75.48, 11.85],
        "reference_area": "Muzhappilangad / Edakkad Coastal Stretch",
        "canonical_mgrs_tile": "43PEP",
        "rationale": (
            "Contains Kerala's prominent drive-in beach, bounded by laterite headlands. "
            "Characterized by high nearshore sediment mobility, longshore drift variation, and "
            "vulnerability to high-tide sea incursions."
        ),
        "center_lat": 11.81,
        "center_lon": 75.44,
        "nominal_coastline_km": 9.1,
    },
    "Kozhikode": {
        "name": "Kozhikode",
        "bbox": [75.76, 11.13, 75.84, 11.21],
        "reference_area": "Beypore Estuary & South Beach",
        "canonical_mgrs_tile": "43PEN",
        "rationale": (
            "Encompasses the mouth of the Chaliyar River, Beypore fishing harbor breakwaters, "
            "and adjacent southern beaches. Estuarine tidal hydrodynamics combined with engineered "
            "hard structures induce pronounced downdrift sediment starvation and rapid shoreline shifting."
        ),
        "center_lat": 11.17,
        "center_lon": 75.80,
        "nominal_coastline_km": 9.3,
    },
    "Malappuram": {
        "name": "Malappuram",
        "bbox": [75.86, 10.74, 75.96, 10.82],
        "reference_area": "Ponnani Harbor & Coastal Spit",
        "canonical_mgrs_tile": "43PEM",
        "rationale": (
            "Ponnani is widely recognized by the National Centre for Coastal Research (NCCR) and "
            "Kerala State Disaster Management Authority (KSDMA) as one of Kerala's most critical "
            "coastal erosion hotspots, suffering recurring seawall collapses and coastal community displacement."
        ),
        "center_lat": 10.78,
        "center_lon": 75.92,
        "nominal_coastline_km": 9.0,
    },
    "Thrissur": {
        "name": "Thrissur",
        "bbox": [75.98, 10.49, 76.08, 10.57],
        "reference_area": "Chavakkad / Chetwai Coastal Sector",
        "canonical_mgrs_tile": "43PFM",
        "rationale": (
            "Low-lying micro-tidal coastal barrier stretch vulnerable to sea swells and coastal flooding. "
            "Features the Chetwai estuary inlet, where dynamic spit migration and wave erosion "
            "regularly alter the intertidal profile."
        ),
        "center_lat": 10.53,
        "center_lon": 76.04,
        "nominal_coastline_km": 9.2,
    },
    "Ernakulam": {
        "name": "Ernakulam",
        "bbox": [76.24, 9.77, 76.32, 9.85],
        "reference_area": "Chellanam Coastal Sector (Critical Hotspot)",
        "canonical_mgrs_tile": "43PFL",
        "rationale": (
            "Universally documented as Kerala's foremost coastal vulnerability ground zero. "
            "Chellanam experiences chronic coastal erosion, tetrapod seawall engineering, and "
            "intense land-to-sea conversion during seasonal swell events."
        ),
        "center_lat": 9.81,
        "center_lon": 76.28,
        "nominal_coastline_km": 9.2,
    },
    "Alappuzha": {
        "name": "Alappuzha",
        "bbox": [76.34, 9.28, 76.42, 9.36],
        "reference_area": "Purakkad / Thottappally Spillway Coast",
        "canonical_mgrs_tile": "43PFL",
        "rationale": (
            "Purakkad and Thottappally coastlines suffer severe chronic beach recession, "
            "repeatedly undermining National Highway 66 and fishing settlements, with active coastal "
            "spit erosion near the Kuttanad drainage spillway."
        ),
        "center_lat": 9.32,
        "center_lon": 76.38,
        "nominal_coastline_km": 9.1,
    },
    "Kollam": {
        "name": "Kollam",
        "bbox": [76.56, 8.84, 76.64, 8.92],
        "reference_area": "Tangasseri / Eravipuram Coastal Belt",
        "canonical_mgrs_tile": "43PFK",
        "rationale": (
            "Encompasses the historic Tangasseri breakwater and southern Eravipuram coast. "
            "The breakwater traps northern littoral drift, triggering severe downdrift shoreline "
            "retreat and cliff erosion along the southern coastal settlements."
        ),
        "center_lat": 8.88,
        "center_lon": 76.60,
        "nominal_coastline_km": 9.1,
    },
    "Thiruvananthapuram": {
        "name": "Thiruvananthapuram",
        "bbox": [76.86, 8.45, 76.95, 8.53],
        "reference_area": "Valiyathura / Shanghumugham Coastal Stretch",
        "canonical_mgrs_tile": "43PFK",
        "rationale": (
            "Critical coastal erosion sector in South Kerala. The historic Valiyathura pier and "
            "Shanghumugham beach road have sustained devastating structural collapses from relentless "
            "high-energy wave action and loss of beach buffer."
        ),
        "center_lat": 8.49,
        "center_lon": 76.94,
        "nominal_coastline_km": 9.2,
    },
}

# Ordered list of all 9 coastal districts from North to South
ORDERED_DISTRICT_NAMES: List[str] = [
    "Kasaragod",
    "Kannur",
    "Kozhikode",
    "Malappuram",
    "Thrissur",
    "Ernakulam",
    "Alappuzha",
    "Kollam",
    "Thiruvananthapuram",
]
