import os
import sys
import logging

sys.path.insert(0, os.path.abspath('backend'))

from services.coastal_retreat import COASTAL_DISTRICTS, get_district_5year_timeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("helios.warm_timelines")

def warm_all():
    districts = list(COASTAL_DISTRICTS.keys())
    logger.info(f"Starting 5-year timeline pre-warming for {len(districts)} districts...")
    for d_name in districts:
        try:
            logger.info(f"Warming 5-year timeline for: {d_name}")
            timeline = get_district_5year_timeline(d_name)
            logger.info(f"✓ {d_name}: cumulative_loss={timeline['cumulative_area_lost_km2']} km2, cumulative_retreat={timeline['cumulative_retreat_m']} m")
        except Exception as exc:
            logger.error(f"Failed warming timeline for {d_name}: {exc}")

if __name__ == "__main__":
    warm_all()
