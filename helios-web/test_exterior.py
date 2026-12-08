import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))
import planetary_computer, pystac_client, rasterio
import rasterio.windows, rasterio.warp, rasterio.features
from shapely.geometry import box, shape, mapping, LineString
import numpy as np
from rules.coastal_districts import COASTAL_DISTRICTS, NDWI_WATER_THRESHOLD
from services.coastal_retreat import _clean_shoreline_geometry

client = pystac_client.Client.open('https://planetarycomputer.microsoft.com/api/stac/v1', modifier=planetary_computer.sign_inplace)
bbox = COASTAL_DISTRICTS['Thrissur']['bbox']
search = client.search(collections=['sentinel-2-l2a'], bbox=bbox, datetime='2024-01-01/2024-01-31', query={'s2:mgrs_tile': {'eq': '43PFM'}})
best = list(search.items())[0]
signed = planetary_computer.sign(best)

with rasterio.open(signed.assets['B03'].href) as src:
    bp = rasterio.warp.transform_bounds('EPSG:4326', src.crs, *bbox)
    win = rasterio.windows.from_bounds(*bp, transform=src.transform)
    b03 = src.read(1, window=win).astype(np.float32)
    win_trans = rasterio.windows.transform(win, src.transform)
    crs = src.crs
with rasterio.open(signed.assets['B08'].href) as src:
    b08 = src.read(1, window=win, out_shape=b03.shape).astype(np.float32)

denom = b03 + b08
ndwi = np.where(denom > 1e-5, (b03 - b08) / denom, -1.0)
water_mask = (ndwi > NDWI_WATER_THRESHOLD).astype(np.uint8)
shapes = list(rasterio.features.shapes(water_mask, transform=win_trans))
polys = [shape(g) for g, v in shapes if v == 1 and shape(g).is_valid]
polys.sort(key=lambda p: p.area, reverse=True)
ocean = polys[0]

# Exterior only!
ocean_ext_4326 = shape(rasterio.warp.transform_geom(crs, 'EPSG:4326', mapping(ocean.exterior)))
shoreline = _clean_shoreline_geometry(ocean_ext_4326, bbox)
coords = list(shoreline.coords) if shoreline.geom_type == 'LineString' else [list(l.coords) for l in shoreline.geoms]
print(f'Using ocean.exterior: type={shoreline.geom_type}, pts={len(coords)}')
if shoreline.geom_type == 'LineString':
    print('  Lat span:', min(p[1] for p in coords), 'to', max(p[1] for p in coords))
    print('  Lon span:', min(p[0] for p in coords), 'to', max(p[0] for p in coords))
