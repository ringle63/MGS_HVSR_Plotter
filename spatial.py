"""Polyline geometry and local GeoTIFF map/profile support. All distances metric."""
from pathlib import Path
from io import BytesIO
import numpy as np
import pandas as pd
from pyproj import Transformer
from shapely.geometry import LineString, Point, mapping
from shapely.ops import transform
import rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling, transform_bounds
from affine import Affine
from PIL import Image

# ============================================================================
# TRANSECT GEOMETRY AND STATION SELECTION
# ============================================================================
# Transform browser vertices [longitude, latitude] into the database local metric CRS; reject
# degenerate lines.
def path_geometry(db, vertices):
    if len(vertices or []) < 2:
        return None
    t = Transformer.from_crs('EPSG:4326', db.attrs['local_crs'], always_xy=True)
    coords = [t.transform(float(p[0]), float(p[1])) for p in vertices]
    line = LineString(coords)
    return line if line.length > 0 and np.isfinite(line.length) else None

# For a drawn path, select stations within the corridor and sort by projected along-line distance.
# Otherwise preserve the supplied station order and compute cumulative point-to-point distances.
def select_section(db, vertices, halfwidth, ordered):
    line = path_geometry(db, vertices)
    if line is None:
        ids = list(dict.fromkeys((i for i in ordered or [] if i in db.index)))
        result = db.loc[ids].copy()
        xy = result[['x', 'y']].to_numpy(float)
        result['distance_km'] = np.r_[
            0,
            np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1)) / 1000
        ] if len(xy) else []
        result['offset_km'] = np.nan
        return (result, None)
    rows = []
    for i, r in db.iterrows():
        if not np.isfinite(r.x + r.y):
            continue
        p = Point(r.x, r.y)
        off = line.distance(p) / 1000
        if off <= halfwidth + 1e-09:
            rows.append((i, line.project(p) / 1000, off))
    result = db.loc[[r[0] for r in rows]].copy()
    result['distance_km'] = [r[1] for r in rows]
    result['offset_km'] = [r[2] for r in rows]
    return (result.sort_values('distance_km', kind='stable'), line)

# Buffer in metres, then transform the corridor polygon back to WGS84 for Leaflet.
def corridor_geojson(db, line, halfwidth):
    if line is None or halfwidth <= 0:
        return None
    inv = Transformer.from_crs(db.attrs['local_crs'], 'EPSG:4326', always_xy=True)
    return mapping(transform(inv.transform, line.buffer(halfwidth * 1000)))
# Ordered low-to-high ramps, evenly spaced stops; opaque valid cells.
COLORS = {
    'surface': [
        (30, 70, 30),
        (54, 135, 52),
        (133, 183, 74),
        (229, 211, 133),
        (179, 123, 75),
        (112, 68, 48),
        (255, 255, 255)
    ],
    'bedrock': [
        (79, 39, 24),
        (143, 63, 31),
        (206, 66, 45),
        (244, 135, 65),
        (249, 221, 107),
        (115, 186, 78),
        (22, 122, 63),
        (170, 220, 163),
        (255, 255, 255)
    ],
    'drift': [
        (255, 250, 199),
        (146, 224, 201),
        (53, 190, 198),
        (23, 139, 196),
        (33, 89, 178),
        (41, 43, 135),
        (58, 16, 92),
        (22, 5, 48)
    ]
}

# ============================================================================
# RASTER PREVIEW AND PROFILE SAMPLING
# ============================================================================
def preview(path, kind):
    """Render a bounded-size Mercator PNG; transparent NoData. Numeric values remain in source raster."""
    with rasterio.open(path) as src:
        if not src.crs:
            raise ValueError('Raster has no CRS')
        tf, w, h = calculate_default_transform(
            src.crs,
            'EPSG:3857',
            src.width,
            src.height,
            *src.bounds
        )
        # Cap preview dimensions without resampling the source file itself.
        scale = max(w / 1400, h / 1400, 1)
        nw, nh = (max(1, int(w / scale)), max(1, int(h / scale)))
        tf = tf * Affine.scale(w / nw, h / nh)
        dest = np.full((nh, nw), np.nan, dtype='float32')
        reproject(
            rasterio.band(src, 1),
            dest,
            src_transform=src.transform,
            src_crs=src.crs,
            src_nodata=src.nodata,
            dst_transform=tf,
            dst_crs='EPSG:3857',
            dst_nodata=np.nan,
            resampling=Resampling.bilinear
        )
        if not np.isfinite(dest).any():
            raise ValueError('Raster has no finite cells in preview')
        # Use the 2nd–98th percentile range for display contrast only.
        lo, hi = np.nanpercentile(dest, [2, 98])
        span = max(float(hi - lo), 1e-09)
        valid = np.isfinite(dest)
        u = np.where(valid, np.clip((dest - lo) / span, 0, 1), 0)
        rgba = np.zeros((*dest.shape, 4), dtype=np.uint8)
        for c in range(3):
            rgba[:, :, c] = np.interp(
                u,
                np.linspace(0, 1, len(COLORS[kind])),
                [x[c] for x in COLORS[kind]]
            ).astype('uint8')
        # Set valid cells opaque and NoData transparent.
        rgba[:, :, 3] = valid.astype('uint8') * 255
        bounds = rasterio.transform.array_bounds(nh, nw, tf)
        west, south, east, north = transform_bounds('EPSG:3857', 'EPSG:4326', *bounds)
        buf = BytesIO()
        Image.fromarray(rgba).save(buf, format='PNG')
        return (buf.getvalue(), [[south, west], [north, east]], [float(lo), float(hi)])

# Transform sample coordinates to the raster CRS, read band 1, mask outside/NoData locations, and
# apply the requested value-unit conversion.
def sample_raster(path, xy, crs, factor=1):
    with rasterio.open(path) as src:
        t = Transformer.from_crs(crs, src.crs, always_xy=True)
        xx, yy = t.transform(xy[:, 0], xy[:, 1])
        coords = list(zip(xx, yy))
        vals = []
        for (x, y), v in zip(coords, src.sample(coords, indexes=1, masked=True)):
            row, col = src.index(x, y)
            vals.append(
                float(v[0]) * factor if 0 <= row < src.height and 0 <= col < src.width and (
                    not np.ma.is_masked(v[0])
                ) else np.nan
            )
        return np.array(vals)

# Sample the drawn centerline at approximately 50 m intervals, capped at 2,000 points; return
# aligned arrays for the available rasters.
def profile(db, line, rasters, factor=1):
    if line is None or not rasters:
        return None
    n = min(2000, max(2, int(np.ceil(line.length / 50)) + 1))
    ds = np.linspace(0, line.length, n)
    xy = np.array([line.interpolate(float(d)).coords[0] for d in ds])
    out = {'distance_km': ds / 1000}
    for kind, path in rasters.items():
        out[kind] = sample_raster(path, xy, db.attrs['local_crs'], factor)
    return out
