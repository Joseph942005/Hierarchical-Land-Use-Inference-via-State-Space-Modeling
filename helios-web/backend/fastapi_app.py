"""
backend/fastapi_app.py
======================
FastAPI implementation of HELIOS ARMOR Web Backend.
Exposes full REST API with OpenAPI documentation, automated validation,
and static file serving.

Run:
    uvicorn backend.fastapi_app:app --host 0.0.0.0 --port 8000 --reload
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# Ensure backend directory is in sys.path
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from api.v1.marine import router as marine_v1_router

app = FastAPI(
    title="HELIOS ARMOR ML Core API",
    description="Earth Observation & Marine Coastal Defense Intelligence Platform",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(marine_v1_router)

FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


@app.get("/api/health")
def health():
    return {"status": "ok", "time": datetime.now(timezone.utc).isoformat() + "Z"}


@app.get("/api/models/status")
def models_status():
    return {
        "system": "HELIOS ARMOR ML Core",
        "status": "OPERATIONAL",
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "models": {
            "marine_floating_debris": {
                "name": "Sentinel-2 MSI Floating Debris Index (FDI)",
                "bands": "B04 (Red), B06 (RedEdge), B08 (NIR), B11 (SWIR1)",
                "drift_engine": "Hydrodynamic Ekman windage + surface flow vectors",
                "status": "OPERATIONAL",
            },
            "marine_hab_water_quality": {
                "name": "Normalized Difference Chlorophyll Index (NDCI)",
                "formula": "(B05 - B04) / (B05 + B04)",
                "metrics": "Chlorophyll-a (mg/m³) + SST Thermal Escalation",
                "status": "OPERATIONAL",
            },
            "marine_live_environment": {
                "provider": "Open-Meteo Marine & Atmospheric API",
                "parameters": ["SST", "Surface Current Flow", "Wave Height", "10m Wind", "Tidal Phase"],
                "status": "OPERATIONAL",
            },
        },
    }


# Mount static frontend
if os.path.isdir(FRONTEND_DIR):
    from fastapi.responses import RedirectResponse

    @app.get("/")
    def index():
        return FileResponse(
            os.path.join(FRONTEND_DIR, "index.html"),
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"}
        )

    @app.get("/vegetation.html")
    def vegetation_page_redirect():
        return RedirectResponse(url="/", status_code=302)

    @app.get("/{page}.html")
    def pages(page: str):
        if page == "vegetation":
            return RedirectResponse(url="/", status_code=302)
        target = os.path.join(FRONTEND_DIR, f"{page}.html")
        if os.path.isfile(target):
            return FileResponse(
                target,
                headers={"Cache-Control": "no-cache, no-store, must-revalidate"}
            )
        raise HTTPException(status_code=404, detail="Page not found")

    static_path = os.path.join(FRONTEND_DIR, "static")
    if os.path.isdir(static_path):
        class NoCacheStaticFiles(StaticFiles):
            async def get_response(self, path: str, scope):
                response = await super().get_response(path, scope)
                response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
                response.headers["Pragma"] = "no-cache"
                response.headers["Expires"] = "0"
                return response

        app.mount("/static", NoCacheStaticFiles(directory=static_path), name="static")


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", "8000"))
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    uvicorn.run("fastapi_app:app", host="127.0.0.1", port=port, app_dir=backend_dir, reload=False)


