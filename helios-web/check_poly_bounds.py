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

shapes = list(rasterio.features.shapes(water_mask, transform=win_trans))
polys = [shape(g) for g, v in shapes if v == 1 and shape(g).is_valid]
polys.sort(key=lambda p: p.area, reverse=True)
print(f"Total water polys: {len(polys)}")
for idx, p in enumerate(polys[:5]):
    p_4326 = shape(rasterio.warp.transform_geom(crs, 'EPSG:4326', mapping(p)))
    b = p_4326.bounds
    print(f"  Poly {idx}: area={p.area:.1f}, bounds=({b[0]:.4f}, {b[1]:.4f}, {b[2]:.4f}, {b[3]:.4f})")
