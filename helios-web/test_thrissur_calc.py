import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))
import sqlite3, json
from shapely.geometry import shape, LineString, MultiLineString
from services.coastal_retreat import haversine_distance_m
import numpy as np

conn = sqlite3.connect('data/marine_analyses.db')
c = conn.cursor()
c.execute('SELECT shoreline_geometry_json FROM coastal_retreat_observations WHERE district_name=? AND year=2024', ('Thrissur',))
g24_json = json.loads(c.fetchone()[0])
c.execute('SELECT shoreline_geometry_json FROM coastal_retreat_observations WHERE district_name=? AND year=2025', ('Thrissur',))
g25_json = json.loads(c.fetchone()[0])
g25 = shape(g25_json)

l0 = LineString(g24_json['coordinates'][3])
l2 = LineString(g24_json['coordinates'][6])
coast_24 = MultiLineString([l0, l2])

dists = []
for k in range(40):
    pt = coast_24.interpolate(k / 39.0, normalized=True)
    n_pt = g25.interpolate(g25.project(pt))
    dists.append(haversine_distance_m(pt.x, pt.y, n_pt.x, n_pt.y))

print(f"Retreat comparing true coastal lines: {np.mean(dists):.2f} meters!")
