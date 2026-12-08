import sqlite3
import json

conn = sqlite3.connect('data/marine_analyses.db')
conn.row_factory = sqlite3.Row
rows = conn.execute('SELECT district_name, older_year, newer_year, retreat_m, comparison_json FROM coastal_retreat_comparisons').fetchall()
print(f"Total comparisons: {len(rows)}")
for r in rows:
    data = json.loads(r['comparison_json'])
    older = data.get('older_shoreline_geojson')
    newer = data.get('newer_shoreline_geojson')
    o_coords = len(older.get('coordinates', [])) if older else 0
    n_coords = len(newer.get('coordinates', [])) if newer else 0
    print(f"{r['district_name']:<20}: Older type={older.get('type') if older else None} (items: {o_coords}), Newer type={newer.get('type') if newer else None} (items: {n_coords}), retreat={r['retreat_m']}m")
