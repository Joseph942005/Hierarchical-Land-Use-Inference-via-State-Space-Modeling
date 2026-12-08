"""
backend/rules/hab.py
====================
Pure Python functions for Harmful Algal Bloom (HAB) & Water Quality analysis:
NDCI computation, empirical Chlorophyll-a estimation, multi-tier ranking,
environmental escalation, and ecological impact derivations.
Zero side-effects, fully deterministic and unit-testable.
"""
from __future__ import annotations

from typing import Tuple, List, Optional
from schemas.marine import HABTier, AlertLevel
from rules import config

# Priority order for tiers: higher index = worse severity
TIER_PRIORITY = [HABTier.NORMAL, HABTier.LOW_RISK, HABTier.MODERATE_BLOOM, HABTier.CRITICAL_HAB]


def compute_ndci(b05: float, b04: float) -> float:
    """
    Computes Normalized Difference Chlorophyll Index (NDCI):
    (B05 - B04) / (B05 + B04)
    B05 is Red-edge (~705nm), B04 is Red (~665nm).
    """
    denom = b05 + b04
    if abs(denom) < 1e-7:
        return 0.0
    return (b05 - b04) / denom


def estimate_chlorophyll_a(ndci: float) -> float:
    """
    Empirical relationship for Chlorophyll-a estimation (Mishra & Mishra, 2012):
    Chl-a (mg/m³) = a + b * NDCI + c * NDCI^2
    Clamped to >= 0.0.
    """
    raw_chla = config.CHLA_COEFF_A + (config.CHLA_COEFF_B * ndci) + (config.CHLA_COEFF_C * (ndci ** 2))
    return max(0.0, round(raw_chla, 2))


def classify_ndci_tier(ndci: float) -> HABTier:
    """
    Assigns HABTier based on NDCI thresholds:
    < 0.0 -> NORMAL
    0.0 to < 0.15 -> LOW_RISK
    0.15 to < 0.35 -> MODERATE_BLOOM
    >= 0.35 -> CRITICAL_HAB
    """
    if ndci < config.NDCI_THRESHOLDS["NORMAL"]:
        return HABTier.NORMAL
    elif ndci < config.NDCI_THRESHOLDS["LOW_RISK"]:
        return HABTier.LOW_RISK
    elif ndci < config.NDCI_THRESHOLDS["MODERATE_BLOOM"]:
        return HABTier.MODERATE_BLOOM
    else:
        return HABTier.CRITICAL_HAB


def classify_chlorophyll_tier(chla: float) -> HABTier:
    """
    Assigns HABTier based on Chlorophyll-a thresholds (mg/m³):
    < 8.0 -> NORMAL
    8.0 to < 20.0 -> LOW_RISK
    20.0 to < 50.0 -> MODERATE_BLOOM
    >= 50.0 -> CRITICAL_HAB
    """
    if chla < config.CHLA_THRESHOLDS_MG_M3["NORMAL"]:
        return HABTier.NORMAL
    elif chla < config.CHLA_THRESHOLDS_MG_M3["LOW_RISK"]:
        return HABTier.LOW_RISK
    elif chla < config.CHLA_THRESHOLDS_MG_M3["MODERATE_BLOOM"]:
        return HABTier.MODERATE_BLOOM
    else:
        return HABTier.CRITICAL_HAB


def determine_hab_tier(
    ndci_tier: HABTier,
    chla_tier: HABTier,
    current_speed_ms: Optional[float] = None,
    sst_c: Optional[float] = None,
    outgoing_current_ms: Optional[float] = None,
) -> Tuple[HABTier, AlertLevel, bool, List[str]]:
    """
    Rule:
    1. Base tier is the WORSE of the NDCI tier and the chlorophyll tier.
    2. Escalate +1 tier if current speed < 0.2 kn AND sea surface temp > 24 °C.
    3. Tag 'HIGH_OFFSHORE_DISPERSION' if outgoing current/tide > 1.5 kn.
    4. Map final tier to shared AlertLevel.
    """
    idx_ndci = TIER_PRIORITY.index(ndci_tier)
    idx_chla = TIER_PRIORITY.index(chla_tier)
    base_idx = max(idx_ndci, idx_chla)

    escalated = False
    tags: List[str] = []

    # Check stagnant warm water escalation
    is_stagnant = current_speed_ms is not None and current_speed_ms < config.STAGNANT_CURRENT_THRESHOLD_MS
    is_warm = sst_c is not None and sst_c > config.WARM_WATER_THRESHOLD_C

    if is_stagnant and is_warm:
        if base_idx < len(TIER_PRIORITY) - 1:
            base_idx += 1
            escalated = True
            tags.append("ESCALATED_WARM_STAGNANT_WATER")

    # Check high offshore dispersion
    eff_outgoing = outgoing_current_ms if outgoing_current_ms is not None else (current_speed_ms or 0.0)
    if eff_outgoing > config.HIGH_OFFSHORE_DISPERSION_THRESHOLD_MS:
        tags.append("HIGH_OFFSHORE_DISPERSION")

    final_tier = TIER_PRIORITY[base_idx]

    # Map to shared AlertLevel
    tier_to_alert = {
        HABTier.NORMAL: AlertLevel.CLEAR,
        HABTier.LOW_RISK: AlertLevel.ADVISORY,
        HABTier.MODERATE_BLOOM: AlertLevel.WARNING,
        HABTier.CRITICAL_HAB: AlertLevel.CRITICAL,
    }
    alert_level = tier_to_alert[final_tier]

    return final_tier, alert_level, escalated, tags


def derive_aquaculture_impact(tier: HABTier, distance_km: Optional[float] = None) -> str:
    """
    Derives aquaculture impact rating.
    Only includes proximity if distance_km is explicitly provided.
    """
    if tier == HABTier.NORMAL:
        base = "Nominal / Minimal Risk to Mariculture"
    elif tier == HABTier.LOW_RISK:
        base = "Low Concern — Ambient phytoplankton baseline within safe limits"
    elif tier == HABTier.MODERATE_BLOOM:
        base = "Elevated Stress Risk — Potential gill irritation and dissolved oxygen nocturnal drop"
    else:
        base = "High Threat — Acute asphyxiation risk and potential toxin accumulation"

    if distance_km is not None:
        return f"{base} (Target Aquaculture Zone within {round(distance_km, 1)} km)"
    return base


def derive_public_health_risk(tier: HABTier) -> str:
    """
    Derives recreational & public health advisory.
    """
    if tier == HABTier.NORMAL:
        return "Safe for recreational bathing and coastal activities."
    elif tier == HABTier.LOW_RISK:
        return "Low risk; open water activities permissible with routine monitoring."
    elif tier == HABTier.MODERATE_BLOOM:
        return "Advisory: Sensitive individuals should avoid contact; possible mild aerosol/dermal irritation."
    else:
        return "High Risk: Potential toxic bloom - field verification required. Suspend beach access & shellfish harvesting."


def derive_anoxia_depletion_threat(tier: HABTier, sst_c: Optional[float], current_speed_ms: Optional[float]) -> str:
    """
    Derives dissolved oxygen depletion / bottom water hypoxia threat.
    """
    warm_factor = sst_c is not None and sst_c > 26.0
    stagnant_factor = current_speed_ms is not None and current_speed_ms < 0.15

    if tier in (HABTier.NORMAL, HABTier.LOW_RISK):
        return "Low Hypoxia Threat — Healthy water column mixing."
    elif tier == HABTier.MODERATE_BLOOM:
        if warm_factor and stagnant_factor:
            return "High Local Hypoxia Risk — High SST and stagnant mixing accelerate organic decay."
        return "Moderate Risk — Nocturnal dissolved oxygen dips expected in nearshore shallows."
    else:
        return "Critical Anoxia Hazard — Massive biomass breakdown likely to trigger acute fish mortality."


def derive_dispersion_trend(current_speed_ms: Optional[float], is_high_dispersion: bool, wind_speed_kmh: Optional[float]) -> str:
    """
    Derives hydraulic dispersion trend.
    """
    if is_high_dispersion:
        return "Rapid Offshore Dispersion — Strong current flushing bloom biomass away from coast."
    if current_speed_ms is not None and current_speed_ms < 0.10:
        return "Accumulative Entrapment — Negligible water exchange favoring in-situ bloom intensification."
    if wind_speed_kmh is not None and wind_speed_kmh > 25.0:
        return "Wind-Driven Advective Drift — Rapid surface slick transport."
    return "Stable Localized Advection — Moderate shelf tidal exchange."
