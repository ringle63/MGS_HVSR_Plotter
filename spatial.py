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

def path_geometry(db, vertices):
    if len(vertices or [])<2:return None
    t=Transformer.from_crs('EPSG:4326',db.attrs['local_crs'],always_xy=True)
    coords=[t.transform(float(p[0]),float(p[1])) for p in vertices]
    line=LineString(coords)
    return line if line.length>0 and np.isfinite(line.length) else None

def select_section(db,vertices,halfwidth,ordered):
    line=path_geometry(db,vertices)
    if line is None:
        ids=list(dict.fromkeys(i for i in (ordered or []) if i in db.index))
        result=db.loc[ids].copy()
        xy=result[['x','y']].to_numpy(float)
        result['distance_km']=np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))/1000] if len(xy) else []
        result['offset_km']=np.nan
        return result,None
    rows=[]
    for i,r in db.iterrows():
        if not np.isfinite(r.x+r.y):continue
        p=Point(r.x,r.y); off=line.distance(p)/1000
        if off<=halfwidth+1e-9:rows.append((i,line.project(p)/1000,off))
    result=db.loc[[r[0] for r in rows]].copy()
    result['distance_km']=[r[1] for r in rows];result['offset_km']=[r[2] for r in rows]
    return result.sort_values('distance_km',kind='stable'),line

def corridor_geojson(db,line,halfwidth):
    if line is None or halfwidth<=0:return None
    inv=Transformer.from_crs(db.attrs['local_crs'],'EPSG:4326',always_xy=True)
    return mapping(transform(inv.transform,line.buffer(halfwidth*1000)))

# Ordered low-to-high ramps, evenly spaced stops; opaque valid cells.
COLORS={
 'surface':[(30,70,30),(54,135,52),(133,183,74),(229,211,133),(179,123,75),(112,68,48),(255,255,255)],
 'bedrock':[(79,39,24),(143,63,31),(206,66,45),(244,135,65),(249,221,107),(115,186,78),(22,122,63),(170,220,163),(255,255,255)],
 'drift':[(255,250,199),(146,224,201),(53,190,198),(23,139,196),(33,89,178),(41,43,135),(58,16,92),(22,5,48)]
}

def preview(path,kind):
    """Render a bounded-size Mercator PNG; transparent NoData. Numeric values remain in source raster."""
    with rasterio.open(path) as src:
        if not src.crs:raise ValueError('Raster has no CRS')
        tf,w,h=calculate_default_transform(src.crs,'EPSG:3857',src.width,src.height,*src.bounds)
        scale=max(w/1400,h/1400,1); nw,nh=max(1,int(w/scale)),max(1,int(h/scale));tf=tf*Affine.scale(w/nw,h/nh)
        dest=np.full((nh,nw),np.nan,dtype='float32')
        reproject(rasterio.band(src,1),dest,src_transform=src.transform,src_crs=src.crs,src_nodata=src.nodata,dst_transform=tf,dst_crs='EPSG:3857',dst_nodata=np.nan,resampling=Resampling.bilinear)
        if not np.isfinite(dest).any():raise ValueError('Raster has no finite cells in preview')
        lo,hi=np.nanpercentile(dest,[2,98]); span=max(float(hi-lo),1e-9)
        valid=np.isfinite(dest);u=np.where(valid,np.clip((dest-lo)/span,0,1),0)
        rgba=np.zeros((*dest.shape,4),dtype=np.uint8)
        for c in range(3):rgba[:,:,c]=np.interp(u,np.linspace(0,1,len(COLORS[kind])),[x[c] for x in COLORS[kind]]).astype('uint8')
        rgba[:,:,3]=valid.astype('uint8')*255
        bounds=rasterio.transform.array_bounds(nh,nw,tf);west,south,east,north=transform_bounds('EPSG:3857','EPSG:4326',*bounds)
        buf=BytesIO();Image.fromarray(rgba).save(buf,format='PNG')
        return buf.getvalue(),[[south,west],[north,east]],[float(lo),float(hi)]

def sample_raster(path,xy,crs,factor=1):
    with rasterio.open(path) as src:
        t=Transformer.from_crs(crs,src.crs,always_xy=True); xx,yy=t.transform(xy[:,0],xy[:,1]); coords=list(zip(xx,yy))
        vals=[]
        for (x,y),v in zip(coords,src.sample(coords,indexes=1,masked=True)):
            row,col=src.index(x,y)
            vals.append(float(v[0])*factor if 0<=row<src.height and 0<=col<src.width and not np.ma.is_masked(v[0]) else np.nan)
        return np.array(vals)

def profile(db, line, rasters, factor=1, stations=None):
    """Sample the native raster along the projected centerline, including every vertex.

    Regular spacing is only a background sampling grid. Add the exact distance of
    every selected station, even off-line stations, so the plotted line is never
    interpolated across its reference position. Preserve the separate samples at
    the actual station coordinates: projecting a station onto the centerline does
    not move the station or its recorded elevation.
    """
    if line is None or not rasters:
        return None
    # Sample no coarser than the finest native pixel size where practical. Convert
    # pixel vectors to the local metric CRS (source rasters may use feet or degrees).
    step_m = 50.
    midpoint = line.interpolate(line.length / 2.)
    for path in rasters.values():
        with rasterio.open(path) as src:
            to_src = Transformer.from_crs(db.attrs['local_crs'], src.crs, always_xy=True)
            to_local = Transformer.from_crs(src.crs, db.attrs['local_crs'], always_xy=True)
            sx, sy = to_src.transform(midpoint.x, midpoint.y)
            tf = src.transform
            coords = np.array([to_local.transform(sx, sy),
                               to_local.transform(sx + tf.a, sy + tf.d),
                               to_local.transform(sx + tf.b, sy + tf.e)])
            sizes = np.linalg.norm(coords[1:] - coords[0], axis=1)
            valid = sizes[np.isfinite(sizes) & (sizes > 0.)]
            if len(valid):
                step_m = min(step_m, float(valid.min()))
    # Bound memory/IO for very long transects or unusually fine rasters; exact
    # vertices and station samples are always retained in addition to this grid.
    n = max(2, int(np.ceil(min(line.length / step_m, 19999.))) + 1)
    vertices = np.asarray(line.coords, dtype=float)
    vertex_distances = np.r_[0., np.cumsum(np.linalg.norm(np.diff(vertices, axis=0), axis=1))]
    vertex_distances[-1] = line.length
    if stations is None:
        stations = db.iloc[0:0]
    station_distances = np.clip(stations['distance_km'].to_numpy(float) * 1000., 0., line.length) if len(stations) else np.empty(0)
    ds = np.unique(np.r_[np.linspace(0, line.length, n), vertex_distances, station_distances])
    xy = np.array([line.interpolate(float(d)).coords[0] for d in ds])
    # Use the exact vertex coordinates (not an interpolated approximation).
    xy[np.searchsorted(ds, vertex_distances)] = vertices
    station_xy = stations[['x', 'y']].to_numpy(float)
    ix = np.searchsorted(ds, station_distances)
    offsets = stations['offset_km'].to_numpy(float) * 1000. if len(stations) else np.empty(0)
    # Exact snapped stations can differ from interpolated coordinates by a few
    # floating-point bits. Use their coordinates only for genuinely on-line points.
    on_line = (offsets <= 1e-6) & (np.linalg.norm(xy[ix] - station_xy, axis=1) <= 1e-6)
    xy[ix[on_line]] = station_xy[on_line]
    out = {'distance_km': ds / 1000., 'station_samples': {}}
    for j, (i, row) in enumerate(stations.iterrows()):
        out['station_samples'][i] = {'distance_km': float(station_distances[j] / 1000.),
                                     'offset_m': float(offsets[j]), 'on_line': bool(on_line[j]),
                                     'centerline': {}, 'station': {}}
    for kind, path in rasters.items():
        # Native cell samples, in the selected vertical units converted to feet.
        # Do not use the resampled map preview or substitute workbook elevations.
        values = sample_raster(path, np.vstack((xy, station_xy)), db.attrs['local_crs'], factor)
        out[kind] = values[:len(ds)]
        for j, i in enumerate(stations.index):
            record = out['station_samples'][i]
            record['centerline'][kind] = float(values[ix[j]])
            record['station'][kind] = float(values[len(ds) + j])
    return out


def profile_qa(profile_data, stations, flags, tolerance_ft=1.):
    """Compare workbook values with the loaded native rasters at station coordinates.

    An off-line station may legitimately differ from the centerline. Only compare
    station-to-station here; report centerline/offset separately in the figure.
    """
    samples = (profile_data or {}).get('station_samples', {})
    discrepancies = []
    for i, row in stations.iterrows():
        record = samples.get(i, {})
        for flag, kind, column, label in (('dem', 'surface', 'ELEVATION', 'DEM'),
                                          ('draft', 'bedrock', 'BedrockRaster_PredictedFt', 'draft bedrock')):
            if flag not in flags:
                continue
            stored = row[column]
            loaded = record.get('station', {}).get(kind, np.nan)
            if np.isfinite(stored) and np.isfinite(loaded) and abs(loaded - stored) > tolerance_ft:
                discrepancies.append((abs(loaded - stored), i, label, loaded - stored))
    if not discrepancies:
        return ''
    discrepancies.sort(reverse=True)
    examples = '; '.join(f'{i} {label} {delta:+.1f} ft' for _, i, label, delta in discrepancies[:3])
    return (f' Raster QA: {len(discrepancies)} station/raster differences exceed {tolerance_ft:g} ft '
            f'(loaded minus workbook: {examples}). Hover the open station reference markers for exact values; '
            'stored station elevations and interpretations have not been changed.')
