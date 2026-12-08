import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))
from services.coastal_retreat import extract_district_observation, compare_district_years

print("Testing Kasaragod observations 2020-2026:")
for yr in [2020, 2021, 2022, 2023, 2024, 2025, 2026]:
    try:
        obs = extract_district_observation("Kasaragod", yr)
        pts = len(obs.shoreline_geometry.get('coordinates', [])) if obs.shoreline_geometry else 0
        print(f"Year {yr}: status={obs.processing_status}, scene={obs.scene_id}, cloud={obs.cloud_cover_percent}%, pts={pts}, error={obs.error_reason}")
    except Exception as e:
        print(f"Year {yr} ERROR: {e}")

print("\nTesting comparisons:")
for o_yr, n_yr in [(2020, 2021), (2021, 2022), (2022, 2023), (2023, 2024), (2024, 2025), (2025, 2026)]:
    try:
        comp = compare_district_years("Kasaragod", newer_year=n_yr, older_year=o_yr)
        print(f"{o_yr}->{n_yr}: status={comp.status}, retreat_m={comp.retreat_m}, area={comp.area_lost_km2}, msg={comp.status_message}")
    except Exception as e:
        print(f"{o_yr}->{n_yr} ERROR: {e}")
