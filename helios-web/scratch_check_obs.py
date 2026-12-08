import sqlite3, json

conn = sqlite3.connect('data/marine_analyses.db')
c = conn.cursor()
c.execute('SELECT year, scene_id, cloud_cover_percent, shoreline_geometry_json FROM coastal_retreat_observations WHERE district_name=? ORDER BY year', ('Kasaragod',))
for yr, sc, cl, geom_json in c.fetchall():
    geom = json.loads(geom_json) if geom_json else None
    pts = len(geom['coordinates']) if geom else 0
    first = geom['coordinates'][0] if geom else None
    last = geom['coordinates'][-1] if geom else None
    print(f"{yr}: scene={sc}, cloud={cl}%, pts={pts}, first={first}, last={last}")
