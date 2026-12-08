import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

import planetary_computer, pystac_client, rasterio
import rasterio.windows, rasterio.warp, rasterio.features
from shapely.geometry import box, shape, mapping, LineString
import numpy as np

from rules.coastal_districts import COASTAL_DISTRICTS, NDWI_WATER_THRESHOLD
from services.coastal_retreat import _clean_shoreline_geometry, haversine_distance_m

client = pystac_client.Client.open('https://planetarycomputer.microsoft.com/api/stac/v1', modifier=planetary_computer.sign_inplace)
bbox = COASTAL_DISTRICTS["Kasaragod"]["bbox"]

extracted = {}
for yr in range(2020, 2027):
    search = client.search(
        collections=['sentinel-2-l2a'],
        bbox=bbox,
        datetime=f'{yr}-01-01/{yr}-01-31',
        query={'s2:mgrs_tile': {'eq': '43PDP'}}
    )
    items = list(search.items())
    valid = [it for it in items if (it.properties.get('eo:cloud_cover', 100) or 0) <= 35.0]
    valid.sort(key=lambda it: it.properties.get('eo:cloud_cover', 100))
    if not valid:
        print(f"{yr}: NO USABLE SCENE")
        continue
    best = valid[0]
    signed = planetary_computer.sign(best)
    cloud = best.properties.get('eo:cloud_cover', 0)
    
    with rasterio.open(signed.assets['B03'].href) as src_b03:
        bounds_proj = rasterio.warp.transform_bounds('EPSG:4326', src_b03.crs, *bbox)
        win = rasterio.windows.from_bounds(*bounds_proj, transform=src_b03.transform)
        b03 = src_b03.read(1, window=win).astype(np.float32)
        win_trans = rasterio.windows.transform(win, src_b03.transform)
        crs = src_b03.crs

    with rasterio.open(signed.assets['B08'].href) as src_b08:
        b08 = src_b08.read(1, window=win, out_shape=b03.shape).astype(np.float32)

    denom = b03 + b08
    with np.errstate(divide='ignore', invalid='ignore'):
        ndwi = np.where(denom > 1e-5, (b03 - b08) / denom, -1.0)
    ndwi = np.nan_to_num(ndwi, nan=-1.0)

    water_mask = (ndwi > NDWI_WATER_THRESHOLD).astype(np.uint8)
    shapes = list(rasterio.features.shapes(water_mask, transform=win_trans))
    water_polys = [shape(g) for g, v in shapes if v == 1 and shape(g).is_valid]
    ocean_poly = max(water_polys, key=lambda p: p.area)
    ocean_4326 = shape(rasterio.warp.transform_geom(crs, 'EPSG:4326', mapping(ocean_poly)))
    shoreline = _clean_shoreline_geometry(ocean_4326.boundary, bbox)
    
    if shoreline:
        coords = list(shoreline.coords)
        extracted[yr] = (best.id, cloud, coords)
        print(f"{yr}: {best.id} (cloud: {cloud:.2f}%) - {len(coords)} pts, span: [{coords[0][0]:.3f}, {coords[0][1]:.3f}] to [{coords[-1][0]:.3f}, {coords[-1][1]:.3f}]")

print("\n--- Consecutive Pairwise Retreat ---")
years = sorted(extracted.keys())
for i in range(len(years) - 1):
    y1, y2 = years[i], years[i+1]
    g1 = LineString(extracted[y1][2])
    g2 = LineString(extracted[y2][2])
    dists = []
    for k in range(40):
        pt = g1.interpolate(k / 39.0, normalized=True)
        n_pt = g2.interpolate(g2.project(pt))
        dists.append(haversine_distance_m(pt.x, pt.y, n_pt.x, n_pt.y))
    mean_ret = np.mean(dists)
    area_lost = (mean_ret / 1000.0) * COASTAL_DISTRICTS["Kasaragod"]["nominal_coastline_km"]
    print(f"{y1} -> {y2}: mean_retreat = {mean_ret:.2f} m, area_lost = {area_lost:.4f} km2")
