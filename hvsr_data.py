"""Read-only input loading and spatial/calibration calculations."""
from pathlib import Path
from functools import lru_cache
import re
import numpy as np
import pandas as pd
from pyproj import CRS, Transformer
from scipy.signal import find_peaks
from scipy.optimize import least_squares
# Accept alternate workbook headings while maintaining the database field names used by the application.
ALIASES = {
    'Field ID': 'FIELDID',
    'Latitude': 'esrignss_latitude',
    'Longitude': 'esrignss_longitude',
    'Elevation (ft)': 'ELEVATION',
    'Peak Frequency (hz)': 'FIELD_FREQ',
    'Bedrock Depth (Calibration Well)': 'DEPTH2BDRK',
    'Data Quality of Reading': 'DATA_QUALITY',
    'Calibration Well ID': 'NEAREST_WELL',
    'Error': 'ERROR',
    'Error (Hz)': 'ERROR',
    'Peak Frequency Error (Hz)': 'ERROR'
}
# Fields needed for coordinates, calibration and draft bedrock comparisons.
REQUIRED = [
    'FIELDID',
    'esrignss_latitude',
    'esrignss_longitude',
    'ELEVATION',
    'FIELD_FREQ',
    'DEPTH2BDRK',
    'DATA_QUALITY',
    'BedrockRaster_PredictedFt'
]

# ============================================================================
# WORKBOOK VALIDATION AND COORDINATES
# ============================================================================
# Normalize identifiers by removing whitespace and using uppercase for matching.
def norm(x):
    return re.sub('\\s+', '', str(x)).upper()

# Load a read-only copy of the workbook, normalize fields, reject missing/duplicate IDs, and
# derive a local metric coordinate system for transect calculations.
def read_database(path, return_original=False):
    original = pd.read_excel(path)
    df = original.rename(columns=ALIASES).copy()
    missing = set(REQUIRED) - set(df.columns)
    if missing:
        raise ValueError(f'Missing fields: {sorted(missing)}')
    if df.FIELDID.isna().any():
        raise ValueError('Blank Field ID in database.')
    df.FIELDID = df.FIELDID.map(norm)
    if df.FIELDID.duplicated().any():
        raise ValueError(
            'Duplicate Field ID: ' + ', '.join(df.loc[df.FIELDID.duplicated(False), 'FIELDID'])
        )
    for col in set(REQUIRED) - {'FIELDID', 'DATA_QUALITY'}:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    df['ERROR'] = pd.to_numeric(df['ERROR'], errors='coerce') if 'ERROR' in df else np.nan
    df['DATA_QUALITY'] = df.DATA_QUALITY.fillna('Unrated').astype(str)
    valid = df.esrignss_latitude.between(-90, 90) & df.esrignss_longitude.between(-180, 180)
    if not valid.any():
        raise ValueError('No valid coordinates.')
    # Local azimuthal equidistant projection, distances in metres.
    lat = df.loc[valid, 'esrignss_latitude'].median()
    lon = df.loc[valid, 'esrignss_longitude'].median()
    crs = CRS.from_proj4(f'+proj=aeqd +lat_0={lat} +lon_0={lon} +datum=WGS84 +units=m +no_defs')
    t = Transformer.from_crs('EPSG:4326', crs, always_xy=True)
    df['x'] = np.nan
    df['y'] = np.nan
    df.loc[valid, 'x'], df.loc[valid, 'y'] = t.transform(
        df.loc[valid, 'esrignss_longitude'].to_numpy(),
        df.loc[valid, 'esrignss_latitude'].to_numpy()
    )
    df = df.set_index('FIELDID', drop=False)
    df.attrs['local_crs'] = crs.to_wkt()
    return (df, original) if return_original else df

# ============================================================================
# ASCII PARSING AND FILE MATCHING
# ============================================================================
# Use resolved path, modification time and file size to invalidate the spectrum cache after edits.
def read_grilla(path):
    p = Path(path).resolve()
    st = p.stat()
    return _read_grilla_cached(str(p), st.st_mtime_ns, st.st_size)

# Parse the Grilla 19-column ASCII format. Keep positive finite frequencies and H/V amplitudes,
# and require a strictly increasing frequency axis.
@lru_cache(maxsize=256)
def _read_grilla_cached(path, mtime, size):
    raw = Path(path).read_text(encoding='utf-8-sig', errors='replace')
    header = next(
        (line for line in raw.splitlines() if line.strip().lower().startswith('site id:')),
        ''
    )
    if not any(('freq.' in line and 'H/V' in line for line in raw.splitlines())):
        raise ValueError('Not a Grilla spectral export')
    rows = []
    for line in raw.splitlines():
        parts = line.split()
        if len(parts) != 19:
            continue
        try:
            rows.append([float(v) for v in parts])
        except ValueError:
            continue
    arr = np.asarray(rows, dtype=float)
    if arr.ndim != 2 or arr.shape[0] < 3:
        raise ValueError('No usable 19-column spectrum')
    # Remove invalid spectral samples without altering valid measured data.
    arr = arr[np.isfinite(arr[:, 0]) & np.isfinite(arr[:, 1]) & (arr[:, 0] > 0) & (arr[:, 1] > 0)]
    if len(arr) < 3 or np.any(np.diff(arr[:, 0]) <= 0):
        raise ValueError('Invalid frequency axis')
    return (header, arr)

# Match ASCII exports by both header and filename. Reject ambiguous matches and exclude all copies
# of duplicate station spectra rather than choosing arbitrarily.
def load_spectra(folder, db, return_report=False):
    curves = {}
    sources = {}
    blocked = set()
    issues = []
    matched = {}
    file_rows = []
    paths = sorted(
        (p for p in Path(folder).rglob('*') if p.is_file() and p.suffix.lower() == '.asc')
    )
    # Escape literal IDs for regex matching; prevent partial matches to longer IDs.
    patterns = {i: re.compile(re.escape(i) + '(?![A-Z0-9-])') for i in db.index}

    # Find station IDs in normalized text while avoiding a match followed by another ID segment.
    def matches(s):
        n = norm(s)
        return {i for i, p in patterns.items() if p.search(n)}
    for path in paths:
        rel = str(path.relative_to(folder))
        i = None
        try:
            header, arr = read_grilla(path)
            ids = matches(header) | matches(path.stem)
            if len(ids) != 1:
                raise ValueError('Unmatched or ambiguous Field ID: ' + ', '.join(sorted(ids)))
            i = ids.pop()
            matched.setdefault(i, []).append(rel)
            if i in sources:
                blocked.add(i)
                curves.pop(i, None)
                issues.append(f'Duplicate spectrum for {i}: {sources[i]} and {rel}; all excluded')
            else:
                curves[i] = arr
                sources[i] = rel
            file_rows.append((rel, i, 'Matched ID'))
        except Exception as e:
            issues.append(f'{rel}: {e}')
            file_rows.append((rel, None, str(e)))
    missing = [i for i in db.index if i not in matched]
    issues.extend((f'{i}: no usable matching ASCII file' for i in missing))
    report = dict(
        files=len(paths),
        records=len(db),
        matched=len(curves),
        duplicate_stations=len(blocked),
        unmatched_stations=len(missing),
        unmatched_files=sum((i is None for _, i, _ in file_rows)),
        matched_files=sum((len(v) for v in matched.values()))
    )
    return (curves, issues, report) if return_report else (curves, issues)

# ============================================================================
# PEAK DETECTION AND CALIBRATION
# ============================================================================
# Return detected local H/V maxima and prominence inside the supplied frequency range; these are
# candidate resonances, not geological classifications.
def candidates(arr, fmin=0.5, fmax=20, prominence=0.15):
    ix, props = find_peaks(arr[:, 1], prominence=prominence)
    return [
        (float(arr[i, 0]), float(arr[i, 1]), float(p)) for i, p in zip(ix, props['prominences']) if fmin <= arr[
            i,
            0
        ] <= fmax
    ]

# Legacy straight-line station selection: project each station onto the segment and filter by
# perpendicular offset.
def transect(db, start, end, corridor_km):
    if start not in db.index or end not in db.index or start == end:
        return pd.DataFrame()
    p = db.loc[start, ['x', 'y']].to_numpy(float)
    q = db.loc[end, ['x', 'y']].to_numpy(float)
    v = q - p
    length = np.linalg.norm(v)
    if not np.isfinite(length) or length <= 0:
        return pd.DataFrame()
    u = v / length
    delta = db[['x', 'y']].to_numpy(float) - p
    s = delta @ u
    o = delta @ np.array([-u[1], u[0]])
    result = db.assign(distance_km=s / 1000, offset_km=o / 1000)
    return result[
        (s >= -1e-06) & (s <= length + 1e-06) & (np.abs(o) <= 1000 * corridor_km)
    ].sort_values('distance_km')

# Quality filter used to hide poor, redo and bad observations when requested.
def eligible_quality(q):
    return str(q).strip().lower() not in {'poor', 'redo', 'bad data', 'bad'}

# Fit D = a × f**b in feet using approved frequency/depth pairs. Power-law fitting minimizes depth
# residuals with a positive coefficient and negative exponent; inverse-frequency mode fixes b =
# -1.
def fit_calibration(pairs, method):
    # Pairs are explicitly approved, spectrum-reviewed picks only.
    f = np.array([p[0] for p in pairs])
    d = np.array([p[1] for p in pairs])
    if len(f) < 2 or np.any(f <= 0) or np.any(d <= 0):
        raise ValueError('Approve at least two valid reviewed well controls.')
    if method == 'power':
        if len(f) < 3 or np.ptp(np.log(f)) < 0.05:
            raise ValueError(
                'Power law requires at least three controls spanning distinct frequencies.'
            )
        # Optimize log(a) to enforce a positive coefficient; residuals are in feet.
        fit = least_squares(
            lambda p: np.exp(p[0]) * f ** p[1] - d,
            [np.log(np.median(d * f)), -1],
            bounds=([-10, -4], [20, -0.001])
        )
        a, b = (np.exp(fit.x[0]), fit.x[1])
    else:
        g = 1 / f
        a, b = (np.dot(g, d) / np.dot(g, g), -1.0)
    rmse = np.sqrt(np.mean((a * f ** b - d) ** 2))
    return (float(a), float(b), float(rmse))
