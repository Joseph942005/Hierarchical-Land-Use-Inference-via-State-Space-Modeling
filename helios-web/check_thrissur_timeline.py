import urllib.request, json
url = 'http://127.0.0.1:8000/api/v1/marine/shoreline/timeline?district=Thrissur'
res = urllib.request.urlopen(url)
data = json.loads(res.read().decode('utf-8'))
for p in data.get('pairwise_comparisons', []):
    print(f"{p.get('older_year')}->{p.get('newer_year')}: status={p.get('status')} retreat={p.get('retreat_m')} msg={p.get('status_message')}")
