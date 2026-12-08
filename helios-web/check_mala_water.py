import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))
import planetary_computer, pystac_client, rasterio
import rasterio.windows, rasterio.warp, rasterio.features
from shapely.geometry import box, shape, mapping, LineString
import numpy as np
from rules.coastal_districts import COASTAL_DISTRICTS, NDWI_WATER_THRESHOLD

client = pystac_client.Client.open('https://planetarycomputer.microsoft.com/api/stac/v1', modifier=planetary_computer.sign_inplace)
bbox = COASTAL_DISTRICTS["Malappuram"]["bbox"]

search = client.search(
    collections=['sentinel-2-l2a'],
    bbox=bbox,
    datetime='2025-01-01/2025-01-31',
    query={'s2:mgrs_tile': {'eq': '43PFM'}}
)
items = list(search.items())
items.sort(key=lambda it: it.properties.get('eo:cloud_cover', 100))
best = items[0]
signed = planetary_computer.sign(best)

with rasterio.open(signed.assets['B03'].href) as src_b03:
    bounds_proj = rasterio.warp.transform_bounds('EPSG:4326', src_b03.crs, *bbox)
    win = rasterio.windows.from_bounds(*bounds_proj, transform=src_b03.transform)
    b03 = src_b03.read(1, window=win).astype(np.float32)
    win_trans = rasterio.windows.transform(win, src_b03.transform)
    crs = src_b03.crs

with rasterio.open(signed.assets['B08'].href) as src_b08:
    b08 = src_b08.read(1, window=win, out_shape=b03.shape).astype(np.float32)

denom = b03 + b08
ndwi = np.where(denom > 1e-5, (b03 - b08) / denom, -1.0)
water_mask = (ndwi > NDWI_WATER_THRESHOLD).astype(np.uint8)

# Check water mask coverage in top vs bottom half of raster
h, w = water_mask.shape
print(f"Raster shape: h={h}, w={w}")
top_half = water_mask[:h//2, :]
bottom_half = water_mask[h//2:, :]
print(f"Top half (lat 10.78-10.82) water pixels: {np.sum(top_half)} / {top_half.size} ({np.mean(top_half)*100:.1f}%)")
print(f"Bottom half (lat 10.74-10.78) water pixels: {np.sum(bottom_half)} / {bottom_half.size} ({np.mean(bottom_half)*100:.1f}%)")
