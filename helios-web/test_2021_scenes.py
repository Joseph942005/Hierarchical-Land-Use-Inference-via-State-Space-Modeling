import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))
import planetary_computer, pystac_client, rasterio
import rasterio.windows, rasterio.warp, rasterio.features
from shapely.geometry import box, shape, mapping, LineString
import numpy as np
from rules.coastal_districts import COASTAL_DISTRICTS, NDWI_WATER_THRESHOLD
from services.coastal_retreat import _clean_shoreline_geometry

client = pystac_client.Client.open('https://planetarycomputer.microsoft.com/api/stac/v1', modifier=planetary_computer.sign_inplace)
bbox = COASTAL_DISTRICTS["Kasaragod"]["bbox"]

search = client.search(
    collections=['sentinel-2-l2a'],
    bbox=bbox,
    datetime='2021-01-01/2021-01-31',
    query={'s2:mgrs_tile': {'eq': '43PDP'}}
)
items = list(search.items())
for it in items:
    signed = planetary_computer.sign(it)
    cloud = it.properties.get('eo:cloud_cover', 0)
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
    if not water_polys:
        continue
    ocean_poly = max(water_polys, key=lambda p: p.area)
    ocean_4326 = shape(rasterio.warp.transform_geom(crs, 'EPSG:4326', mapping(ocean_poly)))
    shoreline = _clean_shoreline_geometry(ocean_4326.boundary, bbox)
    if shoreline:
        if shoreline.geom_type == "LineString":
            coords = list(shoreline.coords)
        else:
            coords = [pt for l in shoreline.geoms for pt in l.coords]
        if coords:
            print(f"2021 scene: {it.id} (cloud: {cloud:.2f}%) - {len(coords)} pts, span: [{coords[0][0]:.3f}, {coords[0][1]:.3f}] to [{coords[-1][0]:.3f}, {coords[-1][1]:.3f}]")
