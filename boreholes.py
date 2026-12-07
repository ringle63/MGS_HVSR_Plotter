"""Read-only borehole ingestion, QA, spatial filtering and lithology rendering.

Location IDs are not statewide unique. Join on ID + county when possible,
never fan out intervals to multiple locations. Keep source interval gaps and
use the approved aggregate class rather than reinterpreting lithology.
"""
from pathlib import Path
from functools import lru_cache, wraps
from threading import RLock
import re
import numpy as np
import pandas as pd
from pyproj import Transformer
from shapely.geometry import Polygon, mapping
from shapely import points, covers, distance, line_locate_point
from shapely.strtree import STRtree
from spatial import sample_raster

LITH_COLORS = {
    'Clay': '#2367d1', 'Clay & Sand': '#25b9b1', 'Diamicton': '#43832c',
    'Fine Sand': '#e6d97b', 'Gravel': '#dc3838', 'Sand & Gravel': '#e3a224',
    'Sand': '#e6db21', 'Topsoil': '#806020', 'Organics': '#5a3620',
    'Unknown': '#a3a3a3', 'Shale': '#526479', 'Limestone': '#8bb4c8',
    'Sandstone': '#ba7e47', 'Dolomite': '#9875b0', 'Mudstone': '#785d66',
    'Gypsum': '#e6afdb', 'Bedrock Unknown': '#555555', 'Slate': '#333849',
    'Anhydrite': '#ca82aa', 'Claystone': '#997f9e', 'Coal': '#171717',
    'Chert & Limestone': '#548b9e', 'Chert': '#647f90', 'Conglomerate': '#a45149',
    'Bedrock': '#4d535a', 'Siltstone': '#ab998b', 'Salt': '#d4b0d8', 'Unclassified': '#c7c7c7'
}


def id_key(value):
    """Case/whitespace normalization only; preserve punctuation and leading zeros.
    Excel numeric API/Wellogic IDs may be presented as an integral float.
    """
    if pd.isna(value):
        return ''
    if isinstance(value, (int, float, np.integer, np.floating)):
        if np.isfinite(value) and float(value).is_integer():
            return str(int(value))
    value = ' '.join(str(value).strip().split()).upper()
    if re.fullmatch(r'\d+\.0+', value):
        value = value.split('.')[0]
    return value


def polygon(vertices):
    """A WGS84 AOI; reject self-intersections/degenerate polygons instead of repairing them."""
    if not vertices:
        return None
    xy = np.asarray(vertices, dtype=float)
    if xy.ndim != 2 or xy.shape[1] != 2 or len(xy) < 3 or len(xy) > 20000:
        raise ValueError('AOI needs 3 or more vertices.')
    if not np.isfinite(xy).all() or (np.abs(xy[:, 0]) > 180).any() or (np.abs(xy[:, 1]) > 90).any():
        raise ValueError('Invalid AOI coordinates.')
    p = Polygon(xy)
    if not p.is_valid or p.area <= 0:
        raise ValueError('AOI is invalid or self-intersecting; redraw it.')
    return p


def filter_stations(db, vertices):
    """No AOI means no map/cross-section stations. Include boundary points."""
    p = polygon(vertices)
    if p is None:
        return db.iloc[:0].copy()
    x = db.esrignss_longitude.to_numpy(float)
    y = db.esrignss_latitude.to_numpy(float)
    finite = np.isfinite(x) & np.isfinite(y)
    mask = np.zeros(len(db), dtype=bool)
    mask[finite] = covers(p, points(x[finite], y[finite]))
    result = db.loc[mask].copy()
    result.attrs.update(db.attrs)
    return result


# Accept the ArcGIS aliases exported in the provided workbooks, plus common raw field names.
LOC_FIELDS = {
    'id': ('Borehole ID', 'BoreholeID', 'BH_ID'),
    'county': ('County',),
    'lat': ('Latitude', 'lat'), 'lon': ('Longitude', 'lon'),
    'dem': ('DEM Elevation (ft)', 'DEM_Elevation', 'DEM_Elev', 'DEM_Elevation_ft'),
    'log_elev': ('Log Elevation (ft)', 'Log_Elevation', 'Log_Elev', 'Log_Elevation_ft'),
    'api': ('API Number', 'API_Number', 'API'),
    'wellogic': ('Wellogic ID', 'WellogicID', 'Wellogic_ID'),
    'objectid': ('OBJECTID',),
}
LITH_FIELDS = {
    'id': ('Borehole ID', 'BoreholeID', 'BH_ID'), 'county': ('County',),
    'top': ('Top Depth (ft)', 'TopDepth', 'TopDepth_ft', 'Top_Depth'),
    'bottom': ('Bottom Depth (ft)', 'BottomDepth', 'BottomDepth_ft', 'Bottom_Depth'),
    'lith': ('Aggregated Lithology Unit', 'Lith_Agg'),
    'formation': ('Formation',), 'objectid': ('OBJECTID',),
}


# Wellogic raw DEPTH is cumulative bottom depth in feet; prefer explicit top
# in the enriched MGS export, otherwise derive it from bottom minus thickness.
# ELEVATION is the reported location elevation, not a verified DEM value.
WELLOGIC_LOC_FIELDS = {
    'id': ('WELLID', 'Well ID'), 'county': ('COUNTY',), 'lat': ('LATITUDE',),
    'lon': ('LONGITUDE',), 'log_elev': ('ELEVATION',), 'objectid': ('OBJECTID',),
}
WELLOGIC_LITH_FIELDS = {
    'id': ('WELLID', 'Well ID'),
    'top': ('Depth: Top (ft)', 'Top Depth (ft)', 'TopDepth'),
    'bottom': ('Depth: Bottom (ft)', 'DEPTH', 'Bottom Depth (ft)'),
    'thickness': ('Thickness of Stratum (ft)', 'THICKNESS'),
    'lith': ('Lith_Agg', 'Agg_Lith', 'AGG', 'Aggregated Lithology Unit',
             'Aggregated Lithology', 'Agg_Lithology', 'Lithology_Agg', 'AggLith'),
    'bedrock_formation': ('Bedrock Group/Formation',),
    'glacial_formation': ('Glacial Group/Formation',),
    'formation': ('Formation',),
    'objectid': ('OBJECTID',),
}
# Translate existing approved codes into shared plot labels, not raw lithology.
WELLOGIC_AGG_CODES = {
    'CLAY': 'Clay', 'CLSA': 'Clay & Sand', 'DIAM': 'Diamicton',
    'FSAN': 'Fine Sand', 'GRAV': 'Gravel', 'SAGR': 'Sand & Gravel',
    'SAND': 'Sand', 'TOPS': 'Topsoil', 'ORGA': 'Organics',
    'UNK': 'Unknown', 'BDRK': 'Bedrock',
}
DRIFT_CLASSES = {'Clay', 'Clay & Sand', 'Diamicton', 'Fine Sand', 'Gravel',
                 'Sand & Gravel', 'Sand', 'Topsoil', 'Organics', 'Unknown'}
BEDROCK_CLASSES = set(LITH_COLORS) - DRIFT_CLASSES - {'Unclassified'}


def wellogic_class(value):
    """Use the supplied aggregate value only. Collapse named bedrock classes."""
    if pd.isna(value) or not str(value).strip():
        return np.nan
    value = str(value).strip()
    value = WELLOGIC_AGG_CODES.get(value.upper(), value)
    known = {name.casefold(): name for name in LITH_COLORS}
    value = known.get(value.casefold(), value)
    if value in BEDROCK_CLASSES:
        return 'Bedrock'
    return value


def _heading(value):
    return re.sub(r'[^a-z0-9]', '', str(value).lower())


def _read_fields(path, aliases, required):
    """Read only necessary columns from full exports; .xls needs xlrd, .xlsx openpyxl."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(path)
    if path.suffix.lower() not in ('.xls', '.xlsx', '.xlsm'):
        raise ValueError(f'Expected an Excel export, got {path.name}')
    engine = 'xlrd' if path.suffix.lower() == '.xls' else 'openpyxl'
    with pd.ExcelFile(path, engine=engine) as book:
        heads = book.parse(nrows=0).columns
        lookup = {_heading(c): c for c in heads}
        chosen = {}
        for target, names in aliases.items():
            for name in names:
                if _heading(name) in lookup:
                    chosen[target] = lookup[_heading(name)]
                    break
        missing = set(required) - chosen.keys()
        if missing:
            raise ValueError(f'{path.name}: missing columns {sorted(missing)}. Use ArcGIS Table To Excel with field aliases or supported field names.')
        df = book.parse(usecols=list(chosen.values()), dtype=object).rename(columns={v:k for k,v in chosen.items()})
    for field in aliases:
        if field not in df:
            df[field] = np.nan
    return df


def _locked(method):
    """The local Waitress server may issue map and plot requests concurrently."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapped


class BoreholeData:
    """Small server-side tables; spatial index contains only uniquely linked logs."""
    def __init__(self, loc, lith):
        self._lock = RLock()
        loc, lith = loc.copy(), lith.copy()
        for df in (loc, lith):
            if 'source' not in df:
                df['source'] = 'MGS'
            raw_key = df.id.map(id_key)
            df['key'] = np.where(raw_key != '', df.source + ':' + raw_key, '')
            df['county_key'] = df.county.map(id_key)
        for c in ('lat', 'lon', 'dem', 'log_elev'):
            loc[c] = pd.to_numeric(loc[c], errors='coerce')
            loc.loc[~np.isfinite(loc[c]) | loc[c].isin([-999, -9999, -99999]), c] = np.nan
        for c in ('top', 'bottom'):
            lith[c] = pd.to_numeric(lith[c], errors='coerce')
        self.report = {'location_rows': len(loc), 'lithology_rows': len(lith)}
        valid_depth = lith.top.notna() & lith.bottom.notna() & np.isfinite(lith.top) & np.isfinite(lith.bottom) & (lith.top >= 0) & (lith.bottom > lith.top)
        self.report['invalid_depth_intervals'] = int((~valid_depth).sum())
        valid_class = lith.lith.notna() & lith.lith.astype(str).str.strip().ne('')
        self.report['unclassified_intervals'] = int((~valid_class).sum())
        self.join_issues = []
        def issue(group, reason, ids=()):
            row = group.iloc[0]
            self.join_issues.append({
                'Source': row.source, 'Borehole ID': row.id, 'County': row.county,
                'Reason': reason, 'Intervals': len(group),
                'Lithology OBJECTIDs': '; '.join(str(v) for v in group.objectid if not pd.isna(v)),
                'Candidate location OBJECTIDs': '; '.join(str(loc.loc[k, 'objectid']) for k in ids),
            })
        for _, g in lith.loc[~valid_depth].groupby(['key', 'county_key'], sort=False):
            issue(g, 'Invalid/missing interval depth')
        lith = lith.loc[valid_depth].copy()
        lith['lith'] = lith.lith.fillna('').astype(str).str.strip().replace('', 'Unclassified')
        lith['formation'] = lith.formation.fillna('').astype(str)
        # Never let a missing location coordinate make a duplicate ID appear unique.
        loc = loc[loc.key != ''].copy().reset_index(drop=True)
        # Fast path for unique ID joins; retain county-aware QA for exceptions.
        unique_loc = loc.loc[~loc.key.duplicated(keep=False)]
        unique_index = pd.Series(unique_loc.index, index=unique_loc.key)
        unique_county = unique_loc.set_index('key').county_key
        mapped = lith.key.map(unique_index)
        mapped_county = lith.key.map(unique_county)
        fast = mapped.notna() & (lith.county_key.eq('') | mapped_county.eq('') |
                                  mapped_county.eq(lith.county_key))
        lith['hole_key'] = mapped.where(fast)
        ambiguous = unmatched = 0
        by_id = loc.groupby('key', sort=False).indices
        by_pair = loc.groupby(['key', 'county_key'], sort=False).indices
        for (key, county), group in lith.loc[~fast].groupby(['key','county_key'], sort=False):
            ids = list(by_id.get(key, [])) if key else []
            if not ids:
                unmatched += len(group)
                issue(group, 'No matching Borehole ID')
                continue
            if county:
                exact = list(by_pair.get((key, county), []))
                if exact:
                    ids = exact
                elif len(ids) != 1 or loc.loc[ids[0], 'county_key'] not in ('', county):
                    unmatched += len(group)
                    issue(group, 'County mismatch or no unique county match', ids)
                    continue
            if len(ids) != 1:
                ambiguous += len(group)
                issue(group, 'Ambiguous location ID', ids)
                continue
            lith.loc[group.index, 'hole_key'] = ids[0]
        self.report.update(ambiguous_intervals=ambiguous, unmatched_intervals=unmatched)
        lith = lith[lith.hole_key.notna()].copy()
        lith['hole_key'] = lith.hole_key.astype(int)
        good = loc.lat.between(-90,90) & loc.lon.between(-180,180) & np.isfinite(loc.lat) & np.isfinite(loc.lon)
        self.report['unlocated_intervals'] = int((~lith.hole_key.isin(loc.index[good])).sum())
        for k, g in lith.loc[~lith.hole_key.isin(loc.index[good])].groupby('hole_key'):
            issue(g, 'Missing/invalid coordinates', [int(k)])
        lith = lith[lith.hole_key.isin(loc.index[good])].copy()
        all_loc = loc
        loc = loc.loc[sorted(lith.hole_key.unique())].copy()
        self.locations = loc
        lith = lith.sort_values(['hole_key','top','bottom'], kind='stable')
        self.intervals = {int(k): g for k,g in lith.groupby('hole_key', sort=False)}
        self.report.update(linked_holes=len(loc), linked_intervals=len(lith), missing_dem_holes=int(loc.dem.isna().sum()))
        # Identify overlapping intervals for QA but don't invent a priority or fill log gaps.
        self.overlaps = {k for k, g in self.intervals.items() if len(g)>1 and
                         (g.top.to_numpy()[1:] < np.maximum.accumulate(g.bottom.to_numpy())[:-1] - 1e-8).any()}
        self.report['overlapping_holes'] = len(self.overlaps)
        for k in sorted(self.overlaps):
            issue(self.intervals[k], 'Overlapping source intervals retained', [k])
        self.geo = points(loc.lon.to_numpy(float), loc.lat.to_numpy(float))
        self.tree = STRtree(self.geo)
        self._scope_key = None
        self._scope = loc.iloc[:0]
        self._section_key = None
        self._section = loc.iloc[:0]
        self._section_rows = []
        # Calibration matching uses all location records, not just AOI and not proximity.
        # Only an exact unique identifier is accepted; ambiguous aliases are not guessed.
        self.identifiers = {}
        self.identifier_sources = {}
        # Include excluded locations to detect identifier ambiguity statewide.
        for k, source, bh_id, api, wellogic in all_loc[['source','id','api','wellogic']].itertuples(index=True, name=None):
            for value in (bh_id, api, wellogic):
                key = id_key(value)
                if key:
                    self.identifiers.setdefault(key, set()).add(int(k))
                    self.identifier_sources.setdefault((str(source), key), set()).add(int(k))

    @_locked
    def scope(self, vertices):
        key = tuple(tuple(v) for v in (vertices or []))
        if key != self._scope_key:
            p = polygon(vertices)
            indices = self.tree.query(p, predicate='covers') if p is not None else []
            self._scope = self.locations.iloc[np.sort(np.asarray(indices, dtype=int))].copy()
            self._scope_key = key
        return self._scope

    def linked_identifier(self, key, sources=('MGS', 'Wellogic')):
        """Prefer an exact unique MGS log among enabled sources, then Wellogic.

        A duplicate ID within either source is never resolved by proximity. A
        Wellogic well referenced in MGS is not an ambiguous cross-source match.
        """
        for source in ('MGS', 'Wellogic'):
            if source not in sources:
                continue
            matches = self.identifier_sources.get((source, key), set())
            if len(matches) > 1:
                return set()
            if len(matches) == 1 and next(iter(matches)) in self.intervals:
                return matches
        return set()

    def calibration_matches(self, db, checked, sources=('MGS', 'Wellogic')):
        ids = set()
        missing = []
        for station in checked or []:
            if station not in db.index:
                continue
            key = id_key(db.loc[station].get('NEAREST_WELL'))
            matches = self.linked_identifier(key, sources) if key else set()
            if len(matches) == 1 and next(iter(matches)) in self.intervals:
                ids.update(matches)
            else:
                missing.append(station)
        return ids, missing

    @_locked
    def paired_section(self, db, stations, aoi, raster=None, factor=1, sources=('MGS', 'Wellogic')):
        """Return uniquely matched logs for selected calibration stations in equal spacing.

        The log retains its own elevation, coordinates and actual interval depths.
        Plotting assigns its schematic x position by station ID, never by distance.
        Respect the AOI for both the station and the linked borehole. The same
        borehole can appear next to more than one selected station if linked twice.
        """
        if not aoi or stations.empty:
            return [], 0, []
        area = self.scope(aoi)
        matches, missing, links = {}, [], []
        for station, r in stations.iterrows():
            if not r.DEPTH2BDRK > 0:
                continue
            key = id_key(r.get('NEAREST_WELL'))
            ids = self.linked_identifier(key, sources) if key else set()
            if len(ids) != 1:
                missing.append(station)
                continue
            hole = next(iter(ids))
            if hole not in area.index or hole not in self.intervals:
                missing.append(station)
                continue
            links.append((station, hole))
            matches[hole] = area.loc[hole]
        # Read missing DEM elevations in a single raster sampling operation.
        elev = {k: float(r.dem) for k, r in matches.items()}
        source = {k: 'Location DEM elevation' for k in matches}
        missing_dem = [k for k in matches if not np.isfinite(elev[k])]
        if raster and missing_dem:
            try:
                t = Transformer.from_crs('EPSG:4326', db.attrs['local_crs'], always_xy=True)
                xx, yy = t.transform([float(matches[k].lon) for k in missing_dem],
                                     [float(matches[k].lat) for k in missing_dem])
                values = sample_raster(raster, np.column_stack([xx, yy]), db.attrs['local_crs'], factor)
                for k, value in zip(missing_dem, values):
                    if np.isfinite(value):
                        elev[k], source[k] = float(value), 'Sampled DEM raster'
            except Exception:
                pass  # Use the same documented fallback as the geographic section.
        for k, r in matches.items():
            if not np.isfinite(elev[k]):
                if np.isfinite(r.log_elev):
                    elev[k], source[k] = float(r.log_elev), 'Reported log elevation (datum unverified)'
                else:
                    source[k] = 'Missing elevation'
        rows = []
        for station, hole in links:
            r = matches[hole]
            rows.append(dict(key=int(hole), id=str(r.id), source=str(r.source), county='' if pd.isna(r.county) else str(r.county),
                station_id=station, elev=elev[hole], elev_source=source[hole],
                overlap=int(hole) in self.overlaps,
                intervals=self.intervals[int(hole)][['top','bottom','lith','formation']].to_dict('records')))
        return rows, sum(not np.isfinite(r['elev']) for r in rows), missing

    @_locked
    def section(self, db, vertices, line, halfwidth, aoi, calibration_only=False, checked=None, raster=None, factor=1, sources=('MGS', 'Wellogic')):
        """Project actual borehole coordinates to the same metric line as HVSR stations.
        Return log rows only inside AOI and corridor, with a documented elevation source.
        """
        if line is None or not aoi:
            return [], 0, []
        matching, missing = self.calibration_matches(db, checked, sources) if calibration_only else (set(), [])
        raster_signature = _file_signature(raster) if raster and Path(raster).is_file() else None
        key = (db.attrs['local_crs'], tuple(tuple(v) for v in vertices), float(halfwidth), tuple(tuple(v) for v in aoi), calibration_only, tuple(sorted(matching)), raster_signature, float(factor), tuple(sorted(sources)))
        if key != self._section_key:
            area = self.scope(aoi)
            # Subset before projection/raster sampling; the full source index stays cached.
            area = area.loc[area.source.isin(sources)]
            if calibration_only:
                area = area.loc[area.index.isin(matching)]
            area = area.copy()
            t = Transformer.from_crs('EPSG:4326', db.attrs['local_crs'], always_xy=True)
            xx, yy = t.transform(area.lon.to_numpy(float), area.lat.to_numpy(float))
            geo = points(xx, yy)
            off = distance(line, geo) / 1000
            keep = off <= halfwidth + 1e-9
            area = area.loc[keep].copy()
            area['distance_km'] = line_locate_point(line, geo[keep]) / 1000
            area['offset_km'] = off[keep]
            area['elev'] = area.dem
            area['elev_source'] = 'Location DEM elevation'
            miss = area.elev.isna()
            if raster and miss.any():
                try:
                    coords = np.column_stack([xx[keep][miss.to_numpy()], yy[keep][miss.to_numpy()]])
                    values = sample_raster(raster, coords, db.attrs['local_crs'], factor)
                    values[~np.isfinite(values)] = np.nan
                    area.loc[miss, 'elev'] = values
                    area.loc[miss & area.elev.notna(), 'elev_source'] = 'Sampled DEM raster'
                except Exception:
                    # Keep other valid logs available; fallbacks/omissions are reported below.
                    pass
            miss = area.elev.isna() & area.log_elev.notna()
            area.loc[miss, 'elev'] = area.loc[miss, 'log_elev']
            area.loc[miss, 'elev_source'] = 'Reported log elevation (datum unverified)'
            self._section = area.sort_values('distance_km', kind='stable')
            rows = []
            for hole_key, r in self._section.iterrows():
                rows.append(dict(key=int(hole_key), id=str(r.id), source=str(r.source), county='' if pd.isna(r.county) else str(r.county),
                    distance_km=float(r.distance_km), offset_km=float(r.offset_km), elev=float(r.elev),
                    elev_source=str(r.elev_source) if np.isfinite(r.elev) else 'Missing elevation',
                    overlap=int(hole_key) in self.overlaps,
                    intervals=self.intervals[int(hole_key)][['top','bottom','lith','formation']].to_dict('records')))
            self._section_rows = rows
            self._section_key = key
        return self._section_rows, sum(not np.isfinite(r['elev']) for r in self._section_rows), missing


def _file_signature(path):
    p = Path(path).resolve()
    s = p.stat()
    return str(p), s.st_mtime_ns, s.st_size


@lru_cache(maxsize=4)
def _read_source(loc_signature, lith_signature, source):
    """Read and normalize a pair of workbooks once per file revision."""
    if source == 'MGS':
        loc = _read_fields(loc_signature[0], LOC_FIELDS, ('id','lat','lon','dem'))
        lith = _read_fields(lith_signature[0], LITH_FIELDS, ('id','top','bottom','lith'))
    elif source == 'Wellogic':
        # Validate the aggregate schema before reading the large location export.
        try:
            lith = _read_fields(lith_signature[0], WELLOGIC_LITH_FIELDS, ('id','bottom','lith'))
        except ValueError as exc:
            if 'missing columns' in str(exc) and "'lith'" in str(exc):
                raise ValueError('Wellogic lithology export lacks an aggregate lithology field (e.g. Lith_Agg). CLASS is not a lithology aggregate; no raw lithology is reclassified.') from exc
            raise
        loc = _read_fields(loc_signature[0], WELLOGIC_LOC_FIELDS, ('id','lat','lon','log_elev'))
        # Prefer the recorded top depth. Raw exports without a top value may
        # derive it from thickness; do not overwrite a nonblank invalid top.
        top = pd.to_numeric(lith.top, errors='coerce')
        thickness = pd.to_numeric(lith.thickness, errors='coerce')
        if not (top.notna().any() or thickness.notna().any()):
            raise ValueError('Wellogic lithology needs top depth or interval thickness in feet.')
        derived = pd.to_numeric(lith.bottom, errors='coerce') - thickness
        missing_top = lith.top.isna() | lith.top.astype(str).str.strip().eq('')
        lith['top'] = top.where(~missing_top, derived)
        lith['lith'] = lith.lith.map(wellogic_class)
        # Optional formation aliases in the enriched export; keep empty if unreported.
        lith['formation'] = lith.formation.astype(object)
        for col in ('bedrock_formation', 'glacial_formation'):
            blank = lith.formation.isna() | lith.formation.astype(str).str.strip().eq('')
            lith.loc[blank, 'formation'] = lith.loc[blank, col]
        # WELLID is the join key; source namespaces prevent cross-source joins.
        loc['wellogic'] = loc.id
    else:
        raise ValueError('Unknown borehole source')
    for frame, schema in ((loc, LOC_FIELDS), (lith, LITH_FIELDS)):
        for col in schema:
            if col not in frame:
                frame[col] = np.nan
        frame['source'] = source
    return loc, lith


@lru_cache(maxsize=4)
def _combine_sources(signatures):
    pairs = [_read_source(loc, lith, source) for source, loc, lith in signatures]
    # Source-qualified join keys prevent accidental MGS-to-Wellogic joins.
    return BoreholeData(pd.concat([p[0] for p in pairs], ignore_index=True),
                        pd.concat([p[1] for p in pairs], ignore_index=True))


def load_boreholes(loc_path, lith_path):
    """Backward-compatible MGS-only loader."""
    return _combine_sources((('MGS', _file_signature(loc_path), _file_signature(lith_path)),))


def load_borehole_sources(mgs_loc, mgs_lith, well_loc, well_lith):
    """Load either or both sources independently; return per-source failures.

    A missing aggregate in Wellogic cannot disable a valid MGS database.
    Cache the statewide source tables and combined spatial index by file signature.
    """
    signatures, messages = [], []
    for source, loc, lith in (('MGS', mgs_loc, mgs_lith), ('Wellogic', well_loc, well_lith)):
        if not loc and not lith:
            messages.append(f'{source}: not configured.')
            continue
        try:
            if not loc or not lith:
                raise ValueError('Both location and lithology paths are required.')
            a, b = _file_signature(loc), _file_signature(lith)
            _read_source(a, b, source)
            signatures.append((source, a, b))
            messages.append(f'{source}: loaded.')
        except Exception as exc:
            messages.append(f'{source}: not loaded — {exc}')
    return (_combine_sources(tuple(signatures)) if signatures else None), messages
