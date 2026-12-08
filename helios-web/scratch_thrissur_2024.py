import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))
import planetary_computer, pystac_client
from rules.coastal_districts import COASTAL_DISTRICTS

client = pystac_client.Client.open('https://planetarycomputer.microsoft.com/api/stac/v1', modifier=planetary_computer.sign_inplace)
bbox = COASTAL_DISTRICTS["Thrissur"]["bbox"]

search = client.search(
    collections=['sentinel-2-l2a'],
    bbox=bbox,
    datetime='2024-01-01/2024-01-31',
    query={'s2:mgrs_tile': {'eq': '43PFM'}}
)
items = list(search.items())
print(f"Found {len(items)} items for Thrissur 2024 with 43PFM:")
for it in items:
    print(f"  {it.id} | cloud: {it.properties.get('eo:cloud_cover')}% | date: {it.datetime}")
