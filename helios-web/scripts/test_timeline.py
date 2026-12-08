import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "backend"))
from services.coastal_retreat import get_district_5year_timeline

tl = get_district_5year_timeline("Ernakulam")
print("5-Year Timeline for:", tl["district_name"])
print("Years:", tl["years"])
print("Cumulative Area Lost:", tl["cumulative_area_lost_km2"], "km2")
print("Cumulative Retreat:", tl["cumulative_retreat_m"], "m")
for p in tl["pairwise_comparisons"]:
    print(f"   {p['older_year']} -> {p['newer_year']}: retreat={p['retreat_m']}m, area_lost={p['area_lost_km2']} km2, status={p['status']}")
