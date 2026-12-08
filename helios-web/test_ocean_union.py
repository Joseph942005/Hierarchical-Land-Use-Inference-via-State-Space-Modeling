import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))
import planetary_computer, pystac_client, rasterio
import rasterio.windows, rasterio.warp, rasterio.features
from shapely.geometry import box, shape, mapping, LineString
from shapely.ops import unary_union
import numpy as np
from rules.coastal_districts import COASTAL_DISTRICTS, NDWI_WATER_THRESHOLD
from services.coastal_retreat import _clean_shoreline_geometry

client = pystac_client.Client.open('https://planetarycomputer.microsoft.com/api/stac/v1', modifier=planetary_computer.sign_inplace)
bbox = COASTAL_DISTRICTS["Malappuram"]["bbox"]

search = client.search(
    collections=['sentinel-2-l2a'],
    bbox=bbox,
    datetime='2025-01-01/2025-01-31',
    query={'s2:mgrs_tile': {'eq': '43PFM'}}
)
best = sorted(list(search.items()), key=lambda it: it.properties.get('eo:cloud_cover', 100))[0]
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

# Filter major water polygons (area > 10,000 sq m)
major_polys = [p for p in polys if p.area > 10000]
ocean_union = unary_union(major_polys)
ocean_4326 = shape(rasterio.warp.transform_geom(crs, 'EPSG:4326', mapping(ocean_union)))

shoreline = _clean_shoreline_geometry(ocean_4326.boundary, bbox)
if shoreline:
    coords = list(shoreline.coords)
    lats = [p[1] for p in coords]
    lons = [p[0] for p in coords]
    print(f"Union shoreline points: {len(coords)}")
    print(f"Lat span: {min(lats):.4f} to {max(lats):.4f} (expected: ~10.74 to ~10.82)")
    print(f"Lon span: {min(lons):.4f} to {max(lons):.4f}")
