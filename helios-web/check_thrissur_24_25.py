import sqlite3, json

conn = sqlite3.connect('data/marine_analyses.db')
c = conn.cursor()
c.execute('SELECT year, scene_id, shoreline_geometry_json FROM coastal_retreat_observations WHERE district_name=? AND year IN (2024, 2025) ORDER BY year', ('Thrissur',))
for yr, sc, gj in c.fetchall():
    geom = json.loads(gj)
    print(f"{yr}: scene={sc}, type={geom['type']}")
    if geom['type'] == 'MultiLineString':
        print(f"  geoms={len(geom['coordinates'])}")
        for i, line in enumerate(geom['coordinates']):
            print(f"    subline {i}: {len(line)} pts, lat span: {min(p[1] for p in line):.4f} to {max(p[1] for p in line):.4f}, lon span: {min(p[0] for p in line):.4f} to {max(p[0] for p in line):.4f}")
    else:
        coords = geom['coordinates']
        print(f"  LineString: {len(coords)} pts, lat span: {min(p[1] for p in coords):.4f} to {max(p[1] for p in coords):.4f}, lon span: {min(p[0] for p in coords):.4f} to {max(p[0] for p in coords):.4f}")
