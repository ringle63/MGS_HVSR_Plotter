"""Utilities for geology polygon overlays and geology-aware cross sections.

This module keeps the shapefile / layer-file logic separate from the main Dash app.
It reads polygon shapefiles, extracts categorical colors from ArcGIS .lyrx files,
renders map previews, and samples surficial / bedrock units at stations or along
transects.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import io
import json
from typing import Dict, Iterable, List, Optional

import geopandas as gpd
import numpy as np
from PIL import Image
from rasterio.features import rasterize
from rasterio.transform import from_bounds
from shapely.geometry import Point

UNKNOWN_LABEL = 'Unknown'
UNKNOWN_COLOR = '#4d4d4d'


def _normalize_vector_path(path: str) -> str:
    p = str(path)
    if p.lower().endswith('.zip') and not p.startswith('zip://'):
        return 'zip://' + p
    return p


def _hex_from_rgba(values):
    if not values:
        return UNKNOWN_COLOR
    rgb = [int(round(float(v))) for v in list(values)[:3]]
    return '#%02x%02x%02x' % tuple(rgb)


def _renderer_classes(renderer: dict):
    for group in renderer.get('groups', []) or []:
        for cls in group.get('classes', []) or []:
            yield cls


def read_lyrx_colors(path: str) -> dict:
    """Extract the categorical field, labels and fill colors from a layer file."""
    data = json.loads(Path(path).read_text())
    renderer = data['layerDefinitions'][0]['renderer']
    fields = renderer.get('fields') or []
    field = fields[0] if fields else None
    classes = []
    for cls in _renderer_classes(renderer):
        values = cls.get('values', []) or []
        if values and isinstance(values[0], dict):
            field_values = values[0].get('fieldValues', [])
            value = field_values[0] if field_values else None
        else:
            value = values[0] if values else None
        symbol_layers = cls.get('symbol', {}).get('symbol', {}).get('symbolLayers', []) or []
        # The first layer is often the outline; prefer the first non-black fill if present.
        fill = UNKNOWN_COLOR
        candidates = [_hex_from_rgba(layer.get('color', {}).get('values')) for layer in symbol_layers]
        if len(candidates) >= 2:
            fill = candidates[1]
        elif candidates:
            fill = candidates[0]
        classes.append({
            'value': value,
            'label': cls.get('label') or str(value),
            'color': fill,
        })
    return {'field': field, 'classes': classes}


@dataclass
class GeologyLayer:
    key: str
    label: str
    unit_field: str
    gdf_wgs84: gpd.GeoDataFrame
    gdf_local: gpd.GeoDataFrame
    color_map: Dict[str, str]
    label_map: Dict[str, str]
    legend: List[dict]
    bounds: List[List[float]]



def load_geology_layer(shape_path: str, lyrx_path: str, key: str, label: str, local_crs) -> GeologyLayer:
    """Load a polygon layer and attach its symbology."""
    sym = read_lyrx_colors(lyrx_path)
    gdf = gpd.read_file(_normalize_vector_path(shape_path))
    if gdf.empty:
        raise ValueError(f'{label} shapefile contains no features.')
    unit_field = sym['field'] if sym['field'] in gdf.columns else None
    if unit_field is None:
        # Fallbacks if the lyrx field name is absent for any reason.
        for candidate in ('MapUnit', 'LABEL', 'Label', 'TEXT_CODE'):
            if candidate in gdf.columns:
                unit_field = candidate
                break
    if unit_field is None:
        raise ValueError(f'Could not determine the categorical field for {label}.')

    gdf = gdf[[unit_field, 'geometry']].copy()
    gdf[unit_field] = gdf[unit_field].astype(str).replace({'None': np.nan, 'nan': np.nan}).fillna(UNKNOWN_LABEL)
    gdf = gdf[gdf.geometry.notnull()].copy()
    if gdf.empty:
        raise ValueError(f'{label} has no usable polygons.')

    color_map = {str(c['value']): c['color'] for c in sym['classes'] if c.get('value') is not None}
    label_map = {str(c['value']): c['label'] for c in sym['classes'] if c.get('value') is not None}

    present_units = list(dict.fromkeys(gdf[unit_field].astype(str).tolist()))
    legend = []
    for unit in present_units:
        legend.append({
            'unit': unit,
            'label': label_map.get(unit, unit),
            'color': color_map.get(unit, UNKNOWN_COLOR),
        })
    if UNKNOWN_LABEL not in [e['unit'] for e in legend]:
        legend.append({'unit': UNKNOWN_LABEL, 'label': UNKNOWN_LABEL, 'color': UNKNOWN_COLOR})

    gdf_wgs84 = gdf.to_crs('EPSG:4326')
    gdf_local = gdf.to_crs(local_crs)
    minx, miny, maxx, maxy = gdf_wgs84.total_bounds
    bounds = [[float(miny), float(minx)], [float(maxy), float(maxx)]]
    return GeologyLayer(
        key=key,
        label=label,
        unit_field=unit_field,
        gdf_wgs84=gdf_wgs84,
        gdf_local=gdf_local,
        color_map=color_map,
        label_map=label_map,
        legend=legend,
        bounds=bounds,
    )



def preview_png(layer: GeologyLayer, width: int = 1400) -> tuple[bytes, list, list[float]]:
    """Rasterize a categorical polygon layer to a transparent PNG for Leaflet."""
    gdf = layer.gdf_wgs84
    minx, miny, maxx, maxy = gdf.total_bounds
    dx = max(maxx - minx, 1e-9)
    dy = max(maxy - miny, 1e-9)
    aspect = dy / dx
    height = int(np.clip(round(width * aspect), 350, 1800))
    transform = from_bounds(minx, miny, maxx, maxy, width, height)

    units = []
    unit_index = {}
    for unit in dict.fromkeys(gdf[layer.unit_field].astype(str).tolist()):
        unit_index[unit] = len(units) + 1
        units.append(unit)

    arr = rasterize(
        [(geom, unit_index.get(str(unit), 0)) for geom, unit in zip(gdf.geometry, gdf[layer.unit_field])],
        out_shape=(height, width),
        fill=0,
        transform=transform,
        dtype='uint16',
        all_touched=False,
    )
    rgba = np.zeros((height, width, 4), dtype=np.uint8)
    for unit, idx in unit_index.items():
        color = layer.color_map.get(unit, UNKNOWN_COLOR)
        rgb = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
        mask = arr == idx
        rgba[mask, :3] = rgb
        rgba[mask, 3] = 235
    # Leave no-data transparent.
    img = Image.fromarray(rgba, mode='RGBA')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return buf.getvalue(), layer.bounds, [0.0, float(max(len(units), 1))]



def _sample_points_from_layer(gdf_local: gpd.GeoDataFrame, points: gpd.GeoDataFrame, unit_field: str,
                              color_map: Dict[str, str], label_map: Dict[str, str], prefix: str):
    # Project query points into the polygon index's CRS, even when geology
    # was loaded before the workbook or the workbook projection has changed.
    if points.crs != gdf_local.crs:
        points = points.to_crs(gdf_local.crs)
    join = gpd.sjoin(points, gdf_local[[unit_field, 'geometry']], how='left', predicate='within')
    out = {}
    for idx, row in join.iterrows():
        unit = row.get(unit_field)
        unit = str(unit) if unit is not None and str(unit) != 'nan' else UNKNOWN_LABEL
        out[idx] = {
            f'{prefix}_unit': unit,
            f'{prefix}_label': label_map.get(unit, unit),
            f'{prefix}_color': color_map.get(unit, UNKNOWN_COLOR),
        }
    for idx in points.index:
        out.setdefault(idx, {
            f'{prefix}_unit': UNKNOWN_LABEL,
            f'{prefix}_label': UNKNOWN_LABEL,
            f'{prefix}_color': UNKNOWN_COLOR,
        })
    return out



def sample_station_geology(section_df, geology: Dict[str, GeologyLayer]) -> Dict[str, dict]:
    """Sample surficial and bedrock polygons at each station location."""
    if section_df is None or section_df.empty or not geology:
        return {}
    points = gpd.GeoDataFrame(index=section_df.index, geometry=gpd.points_from_xy(section_df.x, section_df.y), crs=section_df.attrs.get('local_crs') or next(iter(geology.values())).gdf_local.crs)
    result = {idx: {} for idx in points.index}
    if 'surficial' in geology:
        sampled = _sample_points_from_layer(geology['surficial'].gdf_local, points, geology['surficial'].unit_field,
                                            geology['surficial'].color_map, geology['surficial'].label_map, 'surficial')
        for idx, vals in sampled.items():
            result[idx].update(vals)
    if 'bedrock' in geology:
        sampled = _sample_points_from_layer(geology['bedrock'].gdf_local, points, geology['bedrock'].unit_field,
                                            geology['bedrock'].color_map, geology['bedrock'].label_map, 'bedrock')
        for idx, vals in sampled.items():
            result[idx].update(vals)
    return result



def sample_line_geology(line, distance_km: Iterable[float], geology: Dict[str, GeologyLayer], local_crs=None) -> dict:
    """Sample geology units along a drawn transect at supplied cumulative distances."""
    out = {}
    if line is None or not geology:
        return out
    distances_m = np.asarray(list(distance_km), dtype=float) * 1000.0
    points = [line.interpolate(max(0.0, float(d))) for d in distances_m]
    crs = local_crs or next(iter(geology.values())).gdf_local.crs
    pts = gpd.GeoDataFrame(index=np.arange(len(points)), geometry=points, crs=crs)
    if 'surficial' in geology:
        sampled = _sample_points_from_layer(geology['surficial'].gdf_local, pts, geology['surficial'].unit_field,
                                            geology['surficial'].color_map, geology['surficial'].label_map, 'surficial')
        out['surficial_units'] = [sampled[i]['surficial_unit'] for i in pts.index]
        out['surficial_labels'] = [sampled[i]['surficial_label'] for i in pts.index]
        out['surficial_colors'] = [sampled[i]['surficial_color'] for i in pts.index]
    if 'bedrock' in geology:
        sampled = _sample_points_from_layer(geology['bedrock'].gdf_local, pts, geology['bedrock'].unit_field,
                                            geology['bedrock'].color_map, geology['bedrock'].label_map, 'bedrock')
        out['bedrock_units'] = [sampled[i]['bedrock_unit'] for i in pts.index]
        out['bedrock_labels'] = [sampled[i]['bedrock_label'] for i in pts.index]
        out['bedrock_colors'] = [sampled[i]['bedrock_color'] for i in pts.index]
    return out
