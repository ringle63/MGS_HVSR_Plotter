"""Shared station comparison and frequency-only uncertainty propagation.
ERROR is assumed to be the database peak's symmetric frequency error in Hz.
It is not transferable to a different manually selected peak.
"""
import math
import numpy as np

# Coerce a value to a finite float or return NaN for unavailable data.
def number(value):
    try:
        v = float(value)
        return v if math.isfinite(v) else np.nan
    except (TypeError, ValueError):
        return np.nan

# ============================================================================
# FREQUENCY, DEPTH AND REFERENCE COMPARISONS
# ============================================================================
# Select the interpreted frequency when valid, otherwise the database frequency. Propagate only
# the reported frequency error for the original peak through the negative-exponent depth model;
# compare with well and draft raster reference depths.
def comparison(row, pick, a, b):
    original = number(row.get('FIELD_FREQ'))
    selected = number(pick)
    f = selected if np.isfinite(selected) and selected > 0 else original
    # Use reported uncertainty only if the selected frequency matches the original database peak.
    err = number(row.get('ERROR'))
    if not (
        np.isfinite(f) and f > 0 and np.isfinite(original) and np.isclose(
            f,
            original,
            rtol=0,
            atol=1e-09
        ) and np.isfinite(err) and (err >= 0)
    ):
        err = np.nan
    flo = f - err if np.isfinite(err) else np.nan
    fhi = f + err if np.isfinite(err) else np.nan
    a, b = (number(a), number(b))
    usable = not str(row.get('DATA_QUALITY', '')).strip().lower().startswith('bad') and a > 0 and (
        b < 0
    )

    # Calculate a finite model depth only for an eligible station and positive frequency.
    def depth(freq):
        if not usable or not np.isfinite(freq) or freq <= 0:
            return np.nan
        try:
            return number(a * float(freq) ** b)
        except OverflowError:
            return np.nan
    # With b < 0, higher frequency gives the lower depth bound and vice versa.
    d = depth(f)
    dl = depth(fhi)
    du = depth(flo)
    ground = number(row.get('ELEVATION'))
    draft_e = number(row.get('BedrockRaster_PredictedFt'))
    draft = ground - draft_e
    well = number(row.get('DEPTH2BDRK'))
    if not well > 0:
        well = np.nan
    if not draft > 0:
        draft = np.nan
    # Convert depth bounds to elevation by subtracting from station ground elevation, reversing bound order.
    result = dict(
        frequency=f,
        frequency_error=err,
        frequency_low=flo if flo > 0 else np.nan,
        frequency_high=fhi if fhi > 0 else np.nan,
        depth=d,
        depth_low=dl,
        depth_high=du,
        elevation=ground - d,
        elevation_low=ground - du,
        elevation_high=ground - dl,
        draft_depth=draft,
        draft_elevation=draft_e,
        well_depth=well,
        well_elevation=ground - well
    )

    # Reference minus calculated, relative to the calculated depth (baseline).
    # Bounds are monotonic for positive reference and calculated depths.
    # Compute reference-minus-calculated as a percentage of calculated depth.
    def pct(ref, calc):
        return 100 * (ref - calc) / calc if calc > 0 and np.isfinite(ref) else np.nan
    for label, ref in [('draft', draft), ('well', well)]:
        result.update(
            {
                f'{label}_diff': ref - d,
                f'{label}_diff_low': ref - du,
                f'{label}_diff_high': ref - dl,
                f'{label}_pct': pct(ref, d),
                f'{label}_pct_low': pct(ref, du),
                f'{label}_pct_high': pct(ref, dl)
            }
        )
    return result

# ============================================================================
# EXCEL FIELD MAPPING
# ============================================================================
# Map internal metric names to stable Excel export field names with an HVSR_ prefix.
def export_comparison(m):
    names = {
        'frequency_error': 'PeakError_Hz',
        'frequency_low': 'PeakHzLower',
        'frequency_high': 'PeakHzUpper',
        'depth_low': 'CalcDTB_Lower_ft',
        'depth_high': 'CalcDTB_Upper_ft',
        'elevation_low': 'CalcBedrockElev_Lower_ft',
        'elevation_high': 'CalcBedrockElev_Upper_ft',
        'well_depth': 'ReportedLogDTB_ft',
        'well_elevation': 'ReportedLogElevApprox_ft'
    }
    for prefix, title in [('draft', 'DraftMinusCalc'), ('well', 'ReportedMinusCalc')]:
        names.update(
            {
                f'{prefix}_diff': title + '_ft',
                f'{prefix}_diff_low': title + '_Lower_ft',
                f'{prefix}_diff_high': title + '_Upper_ft',
                f'{prefix}_pct': title + '_pct',
                f'{prefix}_pct_low': title + '_Lower_pct',
                f'{prefix}_pct_high': title + '_Upper_pct'
            }
        )
    return {'HVSR_' + name: m[key] for key, name in names.items()}
