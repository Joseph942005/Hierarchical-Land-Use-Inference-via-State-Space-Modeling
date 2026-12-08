import sqlite3, json

conn = sqlite3.connect('data/marine_analyses.db')
c = conn.cursor()

for dist in ['Malappuram', 'Thrissur']:
    print(f"=== {dist} ===")
    c.execute('SELECT year, scene_id, shoreline_geometry_json FROM coastal_retreat_observations WHERE district_name=? AND year IN (2025, 2026) ORDER BY year', (dist,))
    for yr, sc, gjson in c.fetchall():
        geom = json.loads(gjson)
        coords = geom['coordinates']
        print(f"  {yr}: scene={sc}, pts={len(coords)}")
        print(f"    first 5: {coords[:5]}")
        print(f"    last 5:  {coords[-5:]}")
        # Check if coordinates have many identical or staircase points or if it's a straight line
        lons = [p[0] for p in coords]
        lats = [p[1] for p in coords]
        print(f"    lon min/max: {min(lons):.5f}, {max(lons):.5f}")
        print(f"    lat min/max: {min(lats):.5f}, {max(lats):.5f}")
