import urllib.request, json

try:
    url = 'http://127.0.0.1:8000/api/v1/marine/shoreline/timeline?district=Kasaragod'
    res = urllib.request.urlopen(url)
    data = json.loads(res.read().decode('utf-8'))
    print('Years in timeline:', data.get('years'))
    for p in data.get('pairwise_comparisons', []):
        print(f"{p.get('older_year')}->{p.get('newer_year')}: status={p.get('status')} retreat={p.get('retreat_m')} older_geo={'YES' if p.get('older_shoreline_geojson') else 'NO'} newer_geo={'YES' if p.get('newer_shoreline_geojson') else 'NO'}")
except Exception as e:
    print('API Error:', e)
