"""
backend/llm/narrative.py
========================
Narrative text synthesis for operational dispatch and mitigation notes.
Strict architecture:
- ALL numeric values are pre-computed by deterministic rules engines.
- The LLM only writes three text fields: dispatch_instructions, recommended_mitigation, tidal_transport_note.
- Validated via Pydantic model with temperature 0.
- Exactly 1 retry on JSON validation failure.
- Graceful, deterministic template fallback if no LLM API key is configured or if network fails.
"""
from __future__ import annotations

import os
import json
import urllib.request
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "template").lower()  # "gemini", "openai", or "template"
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")


class NarrativeFields(BaseModel):
    dispatch_instructions: str = Field(..., description="Operational action instructions for maritime response teams")
    recommended_mitigation: str = Field(..., description="Environmental or safety mitigation measures")
    tidal_transport_note: str = Field(..., description="Synthesized trajectory and shoreline risk summary")


SYSTEM_PROMPT = """You are a senior maritime operations and tactical environmental dispatch officer.
Given the pre-computed numerical analysis, output EXACTLY a JSON object with three fields:
1. "dispatch_instructions": concise operational instructions for patrol vessels or monitoring teams.
2. "recommended_mitigation": targeted environmental/containment mitigation recommendations.
3. "tidal_transport_note": concise synthesis of the drift trajectory, tidal phase, and shoreline landfall risk.

CRITICAL RULES:
- Output valid JSON only. Do not compute, alter, or fabricate any numbers.
- Base your narrative entirely on the provided metrics and alert level.
- Keep sentences professional, tactical, and direct.
"""


def _generate_template_debris_narrative(payload: Dict[str, Any]) -> NarrativeFields:
    alert = str(payload.get("alert_level", "CLEAR"))
    dsi = payload.get("dsi", 0.0)
    flagged = payload.get("flagged_debris_pixels", 0)
    area_sqm = payload.get("estimated_area_sqm", 0.0)
    drift = payload.get("drift") or {}
    if hasattr(drift, "model_dump"):
        drift = drift.model_dump()
    elif hasattr(drift, "dict"):
        drift = drift.dict()
    elif not isinstance(drift, dict):
        drift = {}

    eta = drift.get("eta_hours")
    speed_ms = drift.get("speed_ms", 0.0) or 0.0
    dir_deg = drift.get("direction_deg", 0.0) or 0.0
    dist_km = drift.get("shore_distance_km", 0.0) or 0.0
    moving_away = drift.get("moving_away_from_shore", True)

    if alert == "CRITICAL":
        dispatch = (
            f"HIGH PRIORITY TACTICAL ALERT: Immediate mobilization of coastal response craft recommended. "
            f"Dense debris accumulation detected (DSI: {dsi}/10, ~{area_sqm:,.0f} m² coverage across {flagged} pixels). "
            f"Coordinate intercept coordinates with Indian Coast Guard and Kerala Maritime Board."
        )
        mitigation = (
            "Deploy surface containment booms at vulnerable inlet mouths and aquaculture zones. "
            "Stage recovery skimmers and high-capacity trash catamarans at nearest harbor base."
        )
    elif alert == "WARNING":
        dispatch = (
            f"ELEVATED ADVISORY: Task routine offshore patrol cutter to conduct visual reconnaissance. "
            f"Scattered debris field flagged (DSI: {dsi}/10, ~{area_sqm:,.0f} m² total coverage). Maintain satellite re-visit track."
        )
        mitigation = (
            "Alert regional port authorities to monitor shipping fairway. Issue Notice to Mariners (NOTMAR) "
            "regarding floating surface hazards."
        )
    elif alert == "ADVISORY":
        dispatch = (
            f"ROUTINE MONITORING: Low-density anomaly detected (DSI: {dsi}/10). No emergency deployment warranted. "
            "Log observation in regional environmental ledger."
        )
        mitigation = "Continue automated Sentinel-2 optical surveillance and check adjacent harbor cleaning logs."
    else:
        dispatch = "NOMINAL CLEAR STATE: No anomalous floating debris detected on water pixels. Maintain baseline surveillance."
        mitigation = "Standard environmental observation protocols apply."

    if moving_away or eta is None:
        transport = (
            f"Surface drift vector ({speed_ms:.2f} m/s towards {dir_deg:.0f}°) is moving parallel or offshore away from coast. "
            f"Distance to shoreline is {dist_km:.1f} km with zero immediate landfall threat."
        )
    else:
        transport = (
            f"Active onshore transport confirmed: Drift vector ({speed_ms:.2f} m/s towards {dir_deg:.0f}°) "
            f"indicates estimated shoreline landfall in approximately {eta:.1f} hours at {dist_km:.1f} km distance."
        )

    return NarrativeFields(
        dispatch_instructions=dispatch,
        recommended_mitigation=mitigation,
        tidal_transport_note=transport,
    )


def _generate_template_hab_narrative(payload: Dict[str, Any]) -> NarrativeFields:
    tier = str(payload.get("final_tier", "NORMAL"))
    alert = str(payload.get("alert_level", "CLEAR"))
    ndci = payload.get("ndci_mean", 0.0) or 0.0
    chla = payload.get("chlorophyll_a_mg_m3", 0.0) or 0.0
    tags = payload.get("tags") or []
    drift = payload.get("drift") or {}
    if hasattr(drift, "model_dump"):
        drift = drift.model_dump()
    elif hasattr(drift, "dict"):
        drift = drift.dict()
    elif not isinstance(drift, dict):
        drift = {}
    disp_trend = payload.get("dispersion_trend", "Stable localized advection")

    if tier == "CRITICAL_HAB":
        dispatch = (
            f"CRITICAL ECOLOGICAL ALERT: Potential toxic bloom - field verification required. "
            f"Severe chlorophyll-a elevation ({chla:.1f} mg/m³, NDCI: {ndci:.3f}). Dispatch coastal pollution response vessel "
            f"with sterile sampling kit for immediate phytoplankton microscopy and toxin ELISA assays."
        )
        mitigation = (
            "Enact precautionary suspension of shellfish harvesting and aquaculture intake. "
            "Issue beach advisory warnings for coastal bathing zones. Monitor nocturnal dissolved oxygen levels closely."
        )
    elif tier == "MODERATE_BLOOM":
        dispatch = (
            f"MODERATE BLOOM ADVISORY: Significant phytoplankton biomass concentration detected "
            f"({chla:.1f} mg/m³ Chl-a, NDCI: {ndci:.3f}). Request local fisheries department to collect surface water samples."
        )
        mitigation = (
            "Advise mariculture and cage farmers to activate supplemental aeration systems to prevent hypoxia. "
            "Track water column turbidity and temperature anomalies."
        )
    elif tier == "LOW_RISK":
        dispatch = (
            f"LOW RISK NOTICE: Mild localized optical elevation ({chla:.1f} mg/m³ Chl-a). "
            "Log telemetry into regional algal bloom surveillance network."
        )
        mitigation = "Routine coastal observation; notify research stations to monitor satellite trends."
    else:
        dispatch = "NORMAL WATER QUALITY: Baseline phytoplankton concentration detected. Optical parameters within oligotrophic/mesotrophic norms."
        mitigation = "Routine ecological surveillance."

    escalation_note = " (Triggered by stagnant flow and warm sea surface temperature)" if "ESCALATED_WARM_STAGNANT_WATER" in tags else ""
    transport = f"{disp_trend}{escalation_note}. Drift vector {drift.get('speed_ms', 0.0):.2f} m/s towards {drift.get('direction_deg', 0.0):.0f}°."

    return NarrativeFields(
        dispatch_instructions=dispatch,
        recommended_mitigation=mitigation,
        tidal_transport_note=transport,
    )


def generate_narrative(kind: str, payload: Dict[str, Any]) -> Dict[str, str]:
    """
    Produces dispatch_instructions, recommended_mitigation, and tidal_transport_note.
    Attempts LLM generation if configured with retry=1; defaults to robust deterministic templates.
    """
    # 1. Check if external LLM provider configured
    if LLM_PROVIDER == "gemini" and GEMINI_API_KEY:
        try:
            return _call_gemini_with_retry(payload).model_dump()
        except Exception:
            pass  # Fall through to template
    elif LLM_PROVIDER == "openai" and OPENAI_API_KEY:
        try:
            return _call_openai_with_retry(payload).model_dump()
        except Exception:
            pass  # Fall through to template

    # Fallback template
    if kind == "debris":
        return _generate_template_debris_narrative(payload).model_dump()
    else:
        return _generate_template_hab_narrative(payload).model_dump()


def _call_gemini_with_retry(payload: Dict[str, Any], retry: int = 1) -> NarrativeFields:
    """Invokes Google Gemini with Pydantic validation and 1 retry."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
    prompt_text = f"{SYSTEM_PROMPT}\n\nANALYSIS PAYLOAD:\n{json.dumps(payload, default=str)}"

    req_body = {
        "contents": [{"parts": [{"text": prompt_text}]}],
        "generationConfig": {"temperature": 0.0, "response_mime_type": "application/json"},
    }

    for attempt in range(retry + 1):
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(req_body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.loads(r.read().decode("utf-8"))
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                parsed = json.loads(text)
                return NarrativeFields(**parsed)
        except Exception:
            if attempt == retry:
                raise
    raise RuntimeError("Gemini failed after retry")


def _call_openai_with_retry(payload: Dict[str, Any], retry: int = 1) -> NarrativeFields:
    """Invokes OpenAI with Pydantic validation and 1 retry."""
    url = "https://api.openai.com/v1/chat/completions"
    req_body = {
        "model": "gpt-4o-mini",
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(payload, default=str)}
        ]
    }
    for attempt in range(retry + 1):
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(req_body).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {OPENAI_API_KEY}",
                },
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.loads(r.read().decode("utf-8"))
                text = data["choices"][0]["message"]["content"]
                parsed = json.loads(text)
                return NarrativeFields(**parsed)
        except Exception:
            if attempt == retry:
                raise
    raise RuntimeError("OpenAI failed after retry")
