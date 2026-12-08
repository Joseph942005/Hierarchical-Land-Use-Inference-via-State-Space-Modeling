import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))
import sqlite3, json
from shapely.geometry import shape, LineString, MultiLineString
from services.coastal_retreat import haversine_distance_m
import numpy as np

conn = sqlite3.connect('data/marine_analyses.db')
c = conn.cursor()
c.execute('SELECT shoreline_geometry_json FROM coastal_retreat_observations WHERE district_name="Thrissur" AND year=2024')
g24_json = json.loads(c.fetchone()[0])

c.execute('SELECT shoreline_geometry_json FROM coastal_retreat_observations WHERE district_name="Thrissur" AND year=2025')
g25_json = json.loads(c.fetchone()[0])
g25 = shape(g25_json)

# In 2024, filter sublines that match the real coastal stretch (lon >= 76.04)
lines_24 = [LineString(coords) for coords in g24_json['coordinates'] if np.mean([p[0] for p in coords]) >= 76.04 and len(coords) >= 50]
lines_24.sort(key=lambda l: np.mean([p[1] for p in l.coords]), reverse=True)
print(f"Filtered coastal lines in 2024: {len(lines_24)}")
for idx, l in enumerate(lines_24):
    c = list(l.coords)
    print(f"  Line {idx}: {len(c)} pts, lat {min(p[1] for p in c):.4f} to {max(p[1] for p in c):.4f}, lon {min(p[0] for p in c):.4f} to {max(p[0] for p in c):.4f}")

g24_clean = lines_24[0] if len(lines_24) == 1 else MultiLineString(lines_24)

# Compare g24_clean to g25
dists = []
for k in range(40):
    pt = g24_clean.interpolate(k / 39.0, normalized=True)
    n_pt = g25.interpolate(g25.project(pt))
    dists.append(haversine_distance_m(pt.x, pt.y, n_pt.x, n_pt.y))

print(f"Mean retreat 2024 -> 2025 with proper coastal boundary: {np.mean(dists):.2f} meters!")
