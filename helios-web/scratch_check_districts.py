import sqlite3, json

conn = sqlite3.connect('data/marine_analyses.db')
c = conn.cursor()
for dist in ['Malappuram', 'Thrissur', 'Thiruvananthapuram', 'Kasaragod']:
    c.execute('SELECT year, scene_id, cloud_cover_percent, shoreline_geometry_json FROM coastal_retreat_observations WHERE district_name=? AND year IN (2025, 2026) ORDER BY year', (dist,))
    print(f"=== {dist} ===")
    for yr, sc, cl, geom_json in c.fetchall():
        geom = json.loads(geom_json) if geom_json else None
        pts = len(geom['coordinates']) if geom else 0
        first = geom['coordinates'][0] if geom else None
        last = geom['coordinates'][-1] if geom else None
        print(f"  {yr}: {sc} ({cl}% cloud) - {pts} pts, first={first}, last={last}")
