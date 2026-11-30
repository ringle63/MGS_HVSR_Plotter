# v0.7 update — install over v0.6

Stop the previous PyCharm run first. Extract this update into your existing project root, alongside `data/`. Replace `app.py`, `spatial.py`, and the other code files included. Keep the new `assets_v07/` directory intact. The app explicitly loads this directory instead of `assets/`, so old assets cannot mix with the new release. Keep your existing data directory; this update does not include data.

Run `app.py`, then open http://127.0.0.1:8050/ and press Ctrl+F5. The page header should say v0.7. No new dependencies relative to v0.6. If needed run `python -m pip install -r requirements.txt`.

- Raster and basemap selectors and drawing toolbar are above the map. Choose one opaque raster at a time; its five-tick numeric legend is below the map. Colors are stretched over the 2nd–98th percentiles; source raster data remain unchanged.
- Expand the general transect panel and drag a station by the handle. The highlighted insertion edge shows the destination. Arrow Up/Down on a focused handle also reorders. Drawn sections retain geographic ordering.
- Peak options are native Dash radio controls. The checked radio and blue border identify the active frequency. Select Database peak to restore the original; select a detected frequency or click the measured H/V curve to propose a new interpretation.
- Calibration behavior is unchanged from v0.6.

Validation: Python and JavaScript syntax, sample GeoTIFF color/alpha rendering, Chromium pointer reorder event, radio CSS and map controls/legend using a simulated Leaflet/Dash bridge. Live Dash callbacks and actual user GeoTIFFs could not be tested in this environment.

---

# MGS HVSR Plotter v0.6

Local single-user Python/Dash application. The browser is only the UI; your Excel, ASCII and raster data are read on your computer. Source files are never modified. The online map loads Leaflet and public basemap tiles; it needs an internet connection. No AGOL authentication or web-map item integration in this release.

## Install / run in PyCharm

1. Extract this archive to a new project folder (keep your old project as backup). Open the folder containing `app.py` in PyCharm and select a Python 3.12 virtual environment.
2. Run `python -m pip install -r requirements.txt` in PyCharm's terminal.
3. Run `python app.py`, then open http://127.0.0.1:8050/.
4. Set the workbook and ASCII folder paths to your existing files, then click Load / refresh data. Only three example spectra are bundled; point to your complete folder. Duplicate Field IDs are blocking QA exceptions. Duplicate matching spectra are excluded, not silently chosen.

## Raster support

Set three local GeoTIFF paths in Raster sources (or place `Montcalm_DEM_ft_10m.tif`, `Montcalm_BT_V1_EBK.tif`, `Montcalm_DT_V1_EBK.tif` in `data/rasters` before starting). Click Load rasters. Select the common value units (ft or m); all plotted vertical values are feet. Files must have valid horizontal CRS and consistent vertical datum. Choose the overlay(s) in the map layer control. Raster legends are displayed for active overlays. Valid pixels are opaque; NoData remains transparent. Overlay colors are stretched to the 2nd–98th percentile of the preview; not a fixed geologic classification. Public topographic, imagery with reference labels, and OSM basemaps are available. Local raster previews are downsampled for map performance. Profile values are sampled from the original raster cells (nearest cell, no smoothing), at approximately 50 m or coarser for very long lines (maximum 2,000 points). Nodata stays missing. No actual MGS rasters are bundled.

## Transects

- Map uses WGS84 decimal degrees; internal geometry is projected in a local equidistant CRS to calculate distances in kilometres.
- Draw vertices: click map locations or station markers, then Finish. Freehand: drag a curved path then Finish. Vertices snap within 15 screen pixels of a station. Use Undo vertex, Cancel or Clear section. The path is a polyline, not a smoothed mathematical spline. Corridor half-width is each side of the path, including rounded end caps. Each station is projected to its nearest position on the line; its actual sampled elevation remains the station value. The continuous profile follows the centerline, not off-line station locations.
- General transect: clear the drawn path, expand the collapsible General transect panel, select stations and drag the rows to reorder. True distance uses cumulative station-to-station distance; equal spacing uses ordinal slots and a common capped amplitude scale to reduce trace overlap. Neither general transect mode connects independent geological reference samples. Drawn-section equal spacing also uses independent reference bars rather than continuous profiles. Horizontal wiggle deflection is amplitude, never location.
- Detected peak markers are off by default on both graphs. Click the mean H/V curve or choose a frequency bubble. The database peak is the original frequency; detected peaks are mathematical local maxima. Gray = database peak, red = interpreted peak. The two depth-derived frequency guides are computed from the draft raster and reported well depth, not measured spectral peaks. Select the database bubble or Reset to revert. Green = surface, gold dashed = draft model, purple dotted = well control. Well elevation is only an approximation using the HVSR station collar until well-specific elevation is supplied.

## Calibration

- Active equation: D = a f^b in feet, E = station DEM - D. Defaults are exploratory (a = 488.28917, b = -1). No raster value enters the fit.
- Click a calibration table row and Inspect selected row to open the spectrum. Check the checkbox beside Field ID to include a reviewed frequency/depth pair. The interpreted frequency is used if present, otherwise the database frequency. Poor/Redo can be explicitly included for exploration; Bad data, missing spectra and missing frequencies are not included. Checkboxes start unchecked.
- The power law is fit and applied immediately when controls or selected frequencies change. A free fit needs at least three pairs spanning distinct frequencies. To fix the exponent, check Lock exponent above the cross section and enter a negative b (−1 is inverse frequency); at least two valid pairs are required. If the fit cannot be calculated, the last active coefficients remain and the status explains why. Fit RMSE is in-sample, not independent validation.
- Export proposed picks before closing or refreshing. The original database stays unchanged.

## Status / limitations

Tested Python geometry, Grilla parsing, real example data, Plotly figure construction and synthetic GeoTIFF preview/profile calculations. Python source compiles and map JS passes syntax check. Dash unavailable in the build environment, so full browser and callback integration, CDN map connectivity and real MGS raster overlays still need local verification. Borehole/gamma tracks, persistent projects, and authenticated AGOL integration remain future work. 

## Updating v0.5 in place

Stop the running server and back up your project. Copy `app.py`, `plots.py`, `spatial.py`, `hvsr_data.py`, `requirements.txt`, and the contents of `assets/` from this archive over your existing files. Keep your existing `data/` directory (especially your full ASCII folder and GeoTIFFs) and virtual environment. No new dependencies were added in v0.6. Restart `app.py` and refresh the browser.
