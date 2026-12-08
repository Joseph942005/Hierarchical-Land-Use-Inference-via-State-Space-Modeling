import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))
from services.satellite import compute_real_coastline_distance_km

for lat in [10.74, 10.75, 10.76, 10.77, 10.78, 10.79, 10.80, 10.81, 10.82]:
    for lon in [75.84, 75.86, 75.88, 75.90, 75.92, 75.94, 75.96]:
        d = compute_real_coastline_distance_km(lon, lat)
        if d < 0.5:
            print(f"Coast near lat={lat:.2f}, lon={lon:.2f} (dist={d:.2f}km)")
