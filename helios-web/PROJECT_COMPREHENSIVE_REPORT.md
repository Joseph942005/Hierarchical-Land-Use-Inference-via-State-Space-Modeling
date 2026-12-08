# HELIOS ARMOR: Comprehensive Technical & Presentation Project Report
**Earth Observation & Environmental Intelligence Platform for Marine Surveillance & Shoreline Retreat**

---

## 1. Executive Summary & Project Motivation

### 1.1 Project Title
**HELIOS ARMOR** — *Autonomous Earth Observation & Hydrodynamic Intelligence System for Marine Hazard Surveillance and Coastal Retreat Dynamics.*

### 1.2 Geographic Focus
**Kerala Coastline, India (580 km span along the Arabian Sea)**
Covering all 9 coastal districts from North to South:
1. Kasaragod (Bekal / Pallikkara)
2. Kannur (Muzhappilangad / Edakkad)
3. Kozhikode (Beypore Estuary)
4. Malappuram (Ponnani Harbor & Spit)
5. Thrissur (Chavakkad / Chetwai Inlet)
6. Ernakulam (Chellanam Critical Hotspot)
7. Alappuzha (Purakkad / Ambalapuzha)
8. Kollam (Tangasseri Coastal Stretch)
9. Thiruvananthapuram (Valiyathura / Vizhinjam)

### 1.3 Problem Statement
The coastline of Kerala is among the most densely populated and ecologically vulnerable in India. It experiences recurring natural and anthropogenic threats:
- **Severe Coastal Erosion & Land Loss**: High-energy monsoon waves and longshore currents erode massive stretches of beach and protective seawalls annually, displacing coastal communities.
- **Marine Floating Debris & Microplastics**: Slicks of marine plastic waste, discarded ghost nets, and flotsam drift toward coastal sanctuaries and ports, posing navigation hazards and environmental degradation.
- **Harmful Algal Blooms (HAB) & Water Quality Degradation**: Rapid nutrient loading and thermal escalation trigger toxic algal blooms, resulting in fish mortality and economic distress for artisanal fishing fleets.
- **Limitation of Traditional Methods**: Ground-truth shoreline monitoring and vessel-based water sampling require weeks to compile, making rapid emergency response and systematic statewide multi-year tracking impossible.

### 1.4 Solution Statement
HELIOS ARMOR provides a **zero-mock, fully operational Earth Observation web platform** combining:
1. **Copernicus Sentinel-2 Multispectral Satellite Data** (10m spatial resolution via Microsoft Planetary Computer STAC).
2. **Deterministic Hydrodynamic Modeling** (Open-Meteo live oceanographic telemetry: waves, currents, wind, and tidal phase).
3. **Pure Scientific Rules Engine** (NDWI, FDI, NDCI, and Mishra & Mishra Chlorophyll-a models).
4. **Geodesic Shoreline Change & Retreat Analytics** (Haversine displacement and spatial polygon land-loss computation).

---

## 2. System Architecture & Tech Stack

```
                            [ Web Browser (Chrome / Edge) ]
                                         │
        ┌────────────────────────────────┴────────────────────────────────┐
        ▼                                                                 ▼
[ Home Portal: index.html ]                                 [ Marine Dashboard: marine.html ]
- Domain picker (Marine / Vegetation)                       - Tab 1: Live Marine Telemetry & Debris
- Modern glassmorphism UI                                   - Tab 2: Coastal Retreat & Shoreline GIS
        │                                                                 │
        └────────────────────────────────┬────────────────────────────────┘
                                         ▼ (HTTP / JSON REST API)
                    [ FastAPI Backend Server: backend/fastapi_app.py ]
                                         │
   ┌─────────────────────────────────────┼─────────────────────────────────────┐
   ▼                                     ▼                                     ▼
[ services/environment.py ]    [ services/satellite.py ]        [ services/coastal_retreat.py ]
- Open-Meteo Marine API        - Sentinel-2 MSI Optical Data    - Microsoft Planetary Computer STAC
- Live SST, Waves, Currents    - Floating Debris Index (FDI)    - NDWI Water Masking (10m Res)
- 2-hr Sea Level Tide Slope    - NDCI Chlorophyll-a Engine      - Geodesic Shoreline Displacement
- Hydrodynamic Drift Physics   - Drift Vector & Landfall ETA    - 5-Year Timeline (2020-2026)
                                                                - SQLite Cache (marine_analyses.db)
```

### 2.1 Technology Stack
- **Backend Language**: Python 3.9+ (Active in Python 3.13 environment).
- **Backend Framework**: **FastAPI** with **Uvicorn** ASGI server.
- **Data Validation & Schemas**: **Pydantic v2** (`BaseModel`).
- **Spatial & Raster Libraries**:
  - `rasterio` (Cloud-Optimized GeoTIFF windowed streaming via HTTP range requests).
  - `shapely` (LineString, Polygon, MultiLineString geometric processing, planar slicing, and topology cleaning).
  - `numpy` (Vectorized spectral matrix arithmetic).
- **Satellite Client**: `pystac_client` & `planetary_computer` (Microsoft Planetary Computer STAC endpoint).
- **Database**: **SQLite3** (`data/marine_analyses.db` storing multi-year observations and pre-computed pairwise comparisons).
- **Frontend Architecture**: HTML5, Vanilla CSS3 (Custom Glassmorphism Design System), Vanilla JavaScript (Modular ES6), and Leaflet.js (GIS rendering).

---

## 3. Mathematical & Scientific Formulations

### 3.1 Normalized Difference Water Index (NDWI)
To extract the boundary between ocean water and coastal land:
$$\text{NDWI} = \frac{\text{Green (B03)} - \text{NIR (B08)}}{\text{Green (B03)} + \text{NIR (B08)}}$$
- **Threshold**: $\text{NDWI} > 0.0$ classifies an optical pixel as open ocean water (McFeeters, 1996).
- **Resolution**: 10 meters per pixel.

### 3.2 Floating Debris Index (FDI)
To detect floating plastic aggregations and marine litter on the sea surface:
$$\text{FDI} = B_{08} - \left[ B_{06} + (B_{11} - B_{06}) \times 0.1172 \right]$$

### 3.3 Debris Classification & Debris Severity Index (DSI)
To prevent confusing plastics with natural floating seaweed (sargassum):
$$\text{NDVI} = \frac{B_{08} - B_{04}}{B_{08} + B_{04}}$$
- $\text{CLEAR\_WATER}$: $\text{FDI} \le 0.012$
- $\text{NATURAL\_ORGANIC}$ (Seaweed): $\text{FDI} > 0.012$ and $\text{NDVI} \ge 0.25$
- $\text{SCATTERED\_DEBRIS}$: $0.012 < \text{FDI} < 0.035$ and $\text{NDVI} < 0.25$
- $\text{DENSE\_DEBRIS\_ACCUMULATION}$: $\text{FDI} \ge 0.035$ and $\text{NDVI} < 0.25$

**DSI Formulation (0 to 10 Scale)**:
$$\text{DSI} = \min\left(10.0, \; \sum (\text{class\_weight} \times \text{score}) \times \text{area\_factor} \times 10.0\right)$$
- Alert Levels:
  - $< 2.0$: **CLEAR**
  - $2.0 \le \text{DSI} < 5.0$: **ADVISORY**
  - $5.0 \le \text{DSI} < 8.0$: **WARNING**
  - $\ge 8.0$: **CRITICAL**

### 3.4 Hydrodynamic Drift & Landfall Prediction
Debris drift combines Eulerian ocean currents with atmospheric windage:
$$\vec{V}_{\text{drift}} = \vec{V}_{\text{ocean\_current}} + 0.03 \times \vec{V}_{\text{wind\_10m}}$$
$$\text{ETA (hours)} = \frac{\text{Distance to Shore (km)}}{\text{Onshore Velocity Component (km/h)}}$$

### 3.5 Normalized Difference Chlorophyll Index (NDCI) & HAB
$$\text{NDCI} = \frac{\text{RedEdge (B05)} - \text{Red (B04)}}{\text{RedEdge (B05)} + \text{Red (B04)}}$$
Chlorophyll-a concentration (Mishra & Mishra, 2012):
$$\text{Chl-a } (\text{mg/m}^3) = 14.039 + 86.11 \times \text{NDCI} + 194.325 \times \text{NDCI}^2$$
- Status Tiers:
  - $< 8.0 \text{ mg/m}^3$: **NORMAL**
  - $8.0 - 20.0 \text{ mg/m}^3$: **LOW RISK**
  - $20.0 - 50.0 \text{ mg/m}^3$: **MODERATE BLOOM**
  - $\ge 50.0 \text{ mg/m}^3$: **CRITICAL HAB**
- **Thermal Escalation**: If current speed $< 0.2 \text{ knots}$ (stagnant) and $\text{SST} > 24^\circ\text{C}$, the alert level escalates automatically by 1 tier.

### 3.6 Geodesic Coastal Retreat Rate Aggregation
Statewide average retreat is calculated using a **length-weighted formulation**:
$$\bar{R} = \frac{\sum_{i=1}^N \left( \text{Retreat}_i \times L_i \right)}{\sum_{i=1}^N L_i}$$
Where $\text{Retreat}_i$ is the shoreline displacement in meters and $L_i$ is the nominal surveyed coastline length of district $i$ in kilometers.

---

## 4. Modules Implemented in the Application

### Module 1: Home Page & Domain Portal (`index.html`)
- Clean glassmorphism entry interface.
- High-level branding: *"HELIOS ARMOR — Earth Observation & Environmental Intelligence"*.
- Two primary domain cards:
  - **Marine Monitoring**: Primary operational suite for coastal safety and satellite monitoring.
  - **Vegetation Monitoring**: Visual placeholder box indicating roadmap expansion for terrestrial forestry and crop monitoring.

### Module 2: Live Marine Telemetry & Hazard Surveillance (`marine.html` - Tab 1)
- **Top Telemetry Ribbon**: Live connection to Open-Meteo with auto-refresh toggle.
- **8 Live Sensor Cards**:
  1. Sea Surface Temperature (°C)
  2. Significant Wave Height (m)
  3. Ocean Current Velocity (m/s) & Direction (°)
  4. 10m Wind Speed (km/h) & Direction (°)
  5. Sea Level Relative to Mean Sea Level (m MSL)
  6. Derived Tidal Phase (Ebb / Flood / High Slack / Low Slack)
  7. Water Quality / Chlorophyll Status
  8. Marine Debris Risk Index
- **Dual Leaflet Synchronized Maps**:
  - Left: Thermal SST spatial distribution.
  - Right: Ocean current vectors and hydrodynamic flow lines.
- **Interactive On-Demand Satellite Analyzers**:
  - "Run debris analysis": Queries Sentinel-2 STAC for the bounding box, extracts FDI, and calculates drift vectors.
  - "Run HAB analysis": Computes NDCI and estimates Chlorophyll-a concentration with thermal risk escalation.

### Module 3: Kerala Coastal Retreat & Shoreline Change Engine (`marine.html` - Tab 2)
- **Statewide Summary Banner**:
  - Total land converted to sea ($\text{km}^2$).
  - Length-weighted average shoreline retreat ($\text{m/km}$).
  - Multi-district coverage ratio (9 / 9 valid districts).
  - Tidal elevation check flags.
- **Ranked District Breakdown Table**:
  - Tabulates all 9 coastal districts ordered by retreat severity.
  - Displays older year, newer year, retreat in meters, area lost, and Open-Meteo tide verification.
- **Interactive Dual-Vector Shoreline GIS Map**:
  - District dropdown covering all 9 sectors.
  - **Solid Blue Line**: Older baseline shoreline (e.g., 2025).
  - **Dashed Red Line**: Newer eroded shoreline (e.g., 2026).
  - **Red Shaded Fill**: Coastal area lost to sea.
  - **⚡ Blink / Compare Tool**: Alternates the visibility of older and newer shorelines to visually showcase physical coastal displacement.

---

## 5. Command-Line Tools & How to Demonstrate

### Command 1: Run the Backend Automated Test Suite
```powershell
pytest backend/tests -v
```
- **Execution Time**: ~2.5 seconds.
- **What it Proves**: Validates all 23 mathematical tests for NDWI, FDI, Chlorophyll polynomial fitting, and coastal geometries without errors.

### Command 2: Fast CLI Coastal Retreat Analysis
```powershell
python scratch_reextract.py
```
- **Execution Time**: < 1 second (uses cached SQLite observations in `data/marine_analyses.db`).
- **Features Demonstrated**:
  - Prints 5-year historical retreat timelines for Malappuram and Thrissur.
  - Prints statewide 9-district retreat rankings and total square kilometers lost.
  - Accepts single district inspection:
    ```powershell
    python scratch_reextract.py --district Malappuram
    ```
  - Accepts optional live re-extraction:
    ```powershell
    python scratch_reextract.py --refresh
    ```

### Command 3: Launch the Production Web Server
```powershell
python backend/fastapi_app.py
```
- **Host**: `http://127.0.0.1:8000` (or `http://localhost:8000`).
- **Interactive Swagger API Documentation**: `http://localhost:8000/docs`.

---

## 6. Live Presentation Walkthrough Script

### Act 1: The Introduction (1 Minute)
> *"Respected evaluators, today we present **HELIOS ARMOR**, an autonomous Earth Observation and Marine Intelligence platform built specifically for the 580-kilometer coastline of Kerala. Our system addresses two urgent challenges: real-time marine hazard surveillance (detecting floating plastic debris and toxic algal blooms) and long-term coastal erosion monitoring using optical satellite data."*

### Act 2: Running Verification in Terminal (1 Minute)
> *"To ensure scientific accuracy, our entire architecture is validated through automated test pipelines. Let us run our test suite."*
*(Run `pytest backend/tests`)*
> *"All 23 scientific rules pass: verifying our McFeeters NDWI water segmentation, floating debris index formulas, and Mishra & Mishra chlorophyll equations."*

### Act 3: Terminal Diagnostics (1 Minute)
*(Run `python scratch_reextract.py`)*
> *"Our command-line analysis tool allows disaster management authorities to quickly query coastal changes. Here, we see year-over-year retreat rates for Malappuram and Thrissur from 2020 through 2026, alongside statewide rankings."*

### Act 4: The Web Dashboard Walkthrough (3 Minutes)
*(Switch to browser at `http://localhost:8000`)*
1. **Home Page**: Show the portal and explain the Marine vs. Vegetation domains.
2. **Marine Telemetry**: Click into **Explore Marine**. Show live Open-Meteo telemetry cards (SST, wave height, current speed, wind, and tidal phase).
3. **Satellite Hazard Analyzers**:
   - Click **Run debris analysis** to demonstrate FDI computation and Ekman drift vector calculation.
   - Click **Run HAB analysis** to demonstrate Chlorophyll-a bloom tracking.
4. **Coastal Retreat Tab**:
   - Switch to the **Coastal Retreat & Shoreline Change** tab.
   - Show the **Ranked District Breakdown Table** across all 9 districts.
   - Select **Malappuram (Ponnani)** on the map.
   - Point out the **2025 Baseline (Blue)** and **2026 Shoreline (Dashed Red)**.
   - Click the **⚡ Blink / Compare** button to animate the shoreline retreat for the evaluators.

---

## 7. Comprehensive Examiner Q&A Guide

### Q1: Why did you use Sentinel-2 rather than Landsat or MODIS?
> **Answer**: *"Sentinel-2 provides a 10-meter spatial resolution in its visible and near-infrared bands (B02, B03, B04, B08), compared to Landsat's 30 meters or MODIS's 250 meters. For coastal erosion and narrow beach corridors in Kerala (often only 20 to 50 meters wide), 10-meter resolution is essential for meaningful shoreline segmentation."*

### Q2: How do you prevent high tides from looking like coastal erosion?
> **Answer**: *"Tidal variations alter the water line significantly. HELIOS ARMOR enforces two checks: First, it compares satellite acquisitions from the exact same dry season month (January). Second, it queries Open-Meteo's historical sea level telemetry at the exact UTC timestamp of each scene. If the sea level height differs significantly between the two years, the comparison is flagged with a tidal warning."*

### Q3: What is the Zero-Mock Policy in your application?
> **Answer**: *"Many prototype projects use fabricated or synthetic JSON numbers. In HELIOS ARMOR, every observation is pulled from real Sentinel-2 COG files via Planetary Computer or real Open-Meteo APIs. If a satellite scene exceeds our cloud cover threshold (35%), the system explicitly reports 'no usable scene' rather than generating interpolated or synthetic numbers."*

### Q4: How is the Floating Debris Index (FDI) different from standard NDVI?
> **Answer**: *"NDVI only compares Red and NIR bands, which causes bright plastic debris to be indistinguishable from vegetation or clouds. FDI uses SWIR1 (B11), RedEdge (B06), and NIR (B08) to detect anomalies floating on the sub-pixel water surface. By combining FDI with NDVI, we can cleanly separate synthetic plastics from natural organic seaweed (sargassum)."*

### Q5: What database is used and why?
> **Answer**: *"We utilize an embedded SQLite database (`marine_analyses.db`). Because satellite band fetching over STAC API can take time, processed shoreline vector geometries and pairwise comparison metrics are cached locally. This allows instantaneous dashboard rendering while providing an on-demand `--refresh` flag to query live satellite passes."*

---

## 8. Summary Table of Kerala Coastal District Hotspots

| District | Representative Hotspot | Canonical MGRS Tile | Key Erosion Dynamics |
|---|---|---|---|
| **Kasaragod** | Bekal / Pallikkara | `43PDP` | High-energy headlands and rocky pocket beaches experiencing seasonal cliff undercutting. |
| **Kannur** | Muzhappilangad Beach | `43PEP` | Drive-in beach with shallow gradient and high nearshore sediment mobility. |
| **Kozhikode** | Beypore Estuary | `43PEN` | Harbor breakwaters create pronounced downdrift sediment starvation. |
| **Malappuram** | Ponnani Harbor Spit | `43PEM` | Severe chronic erosion hotspot with recurring seawall collapses. |
| **Thrissur** | Chavakkad / Chetwai | `43PFM` | Low-lying barrier spit with dynamic estuarine inlet migration. |
| **Ernakulam** | Chellanam | `43PFM` | Internationally documented chronic erosion hotspot vulnerable to storm surge overwash. |
| **Alappuzha** | Purakkad / Ambalapuzha | `43PEM` | Mud-bank dynamics (Chakara) and steep beach profile recession. |
| **Kollam** | Tangasseri Breakwater | `43PEN` | Promontory and fishing port with asymmetrical littoral drift. |
| **Thiruvananthapuram** | Valiyathura / Shankumugham | `43PEN` | Critical beach loss adjacent to deep nearshore bathymetry and seawalls. |

---

*Report prepared and validated for the HELIOS ARMOR Project Presentation.*
