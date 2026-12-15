# MGS HVSR Plotter

A local Python application developed for the Michigan Geological Survey (MGS) to visualize horizontal-to-vertical spectral ratio (HVSR) measurements, interpret resonance frequencies, calibrate frequency-to-depth relationships using borehole controls, evaluate the bedrock surface along cross sections, and compare HVSR profiles with borehole lithology logs.

The application uses Dash, Plotly and Leaflet. Data processing takes place locally; the browser is the interface. Source workbooks, spectra and rasters are not modified. Internet access is needed for online map resources. ArcGIS Pro and an ArcGIS license are not required.

## Installation

### First-time setup (Windows)

Install Git, Python 3.12 (64-bit recommended), and a recent version of PyCharm if using an IDE. Older PyCharm versions may use packaging tools incompatible with newer Python versions.

1. In PyCharm, choose **Clone Repository** or **Get from Version Control** (the name varies by version), and clone:

   ```text
   https://github.com/ringle63/MGS_HVSR_Plotter.git
   ```

   Alternatively, clone from PowerShell and open the resulting folder in PyCharm:

   ```powershell
   git clone https://github.com/ringle63/MGS_HVSR_Plotter.git
   cd MGS_HVSR_Plotter
   ```

2. From the project root, create an isolated Python environment and install dependencies. If PyCharm has already created a working environment, use its interpreter instead of creating another one.

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install --upgrade pip
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. In PyCharm, select the existing interpreter `.venv\Scripts\python.exe` in the project interpreter settings.
4. Check the data paths described below and copy any missing local data into the project.

Repository access may require GitHub authentication. Python 3.12 is a recommended setup, not an exclusive runtime requirement.

## Run the application

From the project root:

```powershell
.\.venv\Scripts\python.exe app.py
```

Alternatively, run `app.py` in PyCharm using the configured project interpreter. Open [http://127.0.0.1:8050/](http://127.0.0.1:8050/) in a browser. Stop the server with Ctrl+C in the terminal or the Stop button in PyCharm.

## Data setup

Default input paths are relative to the project directory. Alternative paths can be entered in the application.

```text
MGS_HVSR_Plotter/
├── app.py
├── hvsr_data.py
├── plots.py
├── spatial.py
├── station_metrics.py
├── boreholes.py
├── requirements.txt
└── data/
    ├── HVSR_pts.xlsx
    ├── BH_Loc.xls
    ├── BH_Lith.xls
    ├── Wellogic_Loc.xlsx    # optional
    ├── Wellogic_Lith.xlsx   # optional; include aggregate lithology
    ├── ascii/
    │   └── *.asc
    └── rasters/
        ├── Montcalm_DEM_ft_10m.tif
        ├── Montcalm_BT_V1_EBK.tif
        └── Montcalm_DT_V1_EBK.tif
```

- **HVSR workbook:** Excel export (`.xls` or `.xlsx`) of the HVSR station table, including unique Field IDs, coordinates, station elevations, peak frequencies, calibration well depths, quality designations and draft raster bedrock elevations. Retain the original database field names or supported aliases.
- **ASCII spectra:** Grilla spectral exports (`.asc`), matched to Field ID using the file header and/or filename. Nested folders are supported. Duplicate Field IDs block import; duplicate or ambiguous spectrum matches require review.
- **MGS borehole locations and lithology:** Complete ArcGIS Table To Excel exports (`.xls` or `.xlsx`), with field aliases or supported raw field names. The default paths are `data/BH_Loc.xls` and `data/BH_Lith.xls`. The location table must include Borehole ID, latitude, longitude and DEM elevation in feet; County, API Number, Wellogic ID and reported log elevation are used when available. The lithology table must include Borehole ID, interval top and bottom depths in feet, and `Lith_Agg` (alias `Aggregated Lithology Unit`). County and Formation are used when present. The app reads the approved classes as recorded; it does not recalculate aggregation or change source data.
- **Wellogic borehole locations and lithology:** Optional second, independently loaded source. Default names are `Wellogic_Loc.xlsx` and `Wellogic_Lith.xlsx` in `data/`; either can instead be `.xls`. Location fields: `WELLID`, `LATITUDE`, `LONGITUDE`, `ELEVATION` (assumed feet, reported datum unverified), optional `COUNTY`. Lithology fields: `Well ID` / `WELLID`, `Depth: Bottom (ft)` / `DEPTH`, `Depth: Top (ft)` (preferred) or `Thickness of Stratum (ft)` / `THICKNESS`, and `Aggregated Lithology Unit` (or `Lith_Agg`, `Agg_Lith`, `AGG`). If top is missing, calculate bottom minus thickness. The enriched export uses the approved codes `CLAY`, `CLSA`, `DIAM`, `FSAN`, `GRAV`, `SAGR`, `SAND`, `TOPS`, `ORGA`, `UNK`, and `BDRK`, which are translated only to their shared legend labels. `BDRK` and known named bedrock classes become `Bedrock` for Wellogic only. Optional bedrock and glacial formation names are retained for hover details. The `CLASS` field is not an aggregate lithology field. Missing aggregate columns are reported and that source is not loaded; MGS remains usable. Copy the corrected `Wellogic_Lith_Actual.xlsx` to `data/Wellogic_Lith.xlsx` (replace the earlier incorrect export), or point the Wellogic lithology input directly at the corrected file. Clear both paths to disable either source. No raw lithology/modifier classification is performed.
- **Rasters:** Optional local GeoTIFFs for DEM, draft bedrock elevation (BT), and drift thickness (DT). The large DEM is excluded from Git and must be copied locally if needed. Rasters must have valid horizontal coordinate reference systems and consistent vertical units/datums. Select the appropriate raster value units (feet or meters); cross-section elevations and depths are displayed in feet.

## Workflow

### 1. Load data and configure the map

All main workspaces are independently collapsible. Click a workspace or option-group heading to expand or collapse it. Collapsing retains selections, values and peak picks. Map and chart sizes are refreshed when a workspace reopens.

Expand **Data sources — workbook and Grilla spectra**, verify the input paths and click **Load / refresh data**. Check import counts and QA issues for missing or duplicate spectra. Expand **Raster sources — DEM / bedrock / drift thickness**, verify the paths and units, and click **Load rasters**. Use the map controls to select a basemap or raster overlay. Map symbols: green triangle = live calibration, purple diamond = calibration station not used in the live fit, blue circle (gray if no spectrum) = other HVSR, brown square = MGS borehole log, teal cross = Wellogic borehole log. Toggle each borehole source independently in Map & transect options. The orange selection outline remains independent. In **Borehole sources**, confirm the four location and lithology paths (two per database). The full exports are read on the server only after a valid mapping area is defined; use **Load / refresh boreholes** after replacing either source.

Click **Draw mapping area**, click at least three polygon vertices, then **Finish**. The map and cross-section selection are limited to the area, including its boundary. A self-intersecting or degenerate polygon is rejected. Drawing or clearing the area resets the transect/manual station selection (but not saved interpreted peaks). Use **Select all** to make a general section from all HVSR stations in the area, or draw a transect. The calibration workspace and full-database Excel export retain the full HVSR dataset, so changing the AOI does not silently change the fit.

### 2. Build a cross section

- **Drawn transect:** Draw a polyline on the map using vertices or freehand drawing. Adjust the corridor half-width (distance on each side of the centerline) to select nearby stations and boreholes. Enter a numeric half-width in feet, from 1 to 100,000 (decimals within that range are allowed). Press Enter or click outside the input to apply. Invalid or blank edits keep the previous valid width and do not reset the map or transect. The saved project still stores the physical half-width in kilometres; older project widths are converted to feet when loaded, and values outside the new range are adjusted to the nearest limit with a notification. True-distance spacing projects stations onto the transect centerline, with distance shown in feet or miles.
- **General transect:** Select stations from the map or station list without drawing a line. To convert an existing drawn section, click **Use corridor stations as manual** after its corridor selection is ready. Switching between Inspect points and Select points alone does not delete a drawn line. Stations are equally spaced, alphabetically ordered by Field ID by default, and can be reordered manually.
- **Display:** The **Cross-section options** heading collapses all controls while leaving the plot visible. Inside it, independently collapsible controls are grouped into Calibration equation, Axes & spacing (including horizontal spacing and distance units), Trace & reference styling, and Layers & labels. Choose frequency, calculated depth or calculated elevation. Adjust trace amplitude, station labels, peak markers, reference overlays and Y-axis bounds. Use Plotly pan and zoom to inspect the section. The graph now uses a fixed-size responsive canvas; equal-spacing sections with more than 25 stations initially show approximately 25, and you can pan/zoom to the rest or reset the axes. All spectral samples remain in the figure. Blank Y-axis bounds are automatic.

**Borehole lithology:** Select calculated elevation or depth. For geographic sections, draw a transect and choose True distance. Boreholes within the same corridor and AOI are independently projected onto the transect centerline using their own coordinates, even if no HVSR station lies in the corridor. In **Cross-section layers & labels**, check **Show MGS boreholes** and/or **Show Wellogic boreholes**, **Calibration wells only** (drawn sections; all uniquely linked reported well controls, not just active fit controls), **Calibration logs in equal spacing**, **Borehole ID labels**, and **Lithology legend** as desired; adjust stick width in pixels. The two independent map checkboxes display locations with linked lithology logs; they do not affect section visibility. Hover a stick for interval depths, thickness, lithology, formation, offset and elevation source. Lithology colors are assigned consistently across figures; unused classes are omitted from the legend. In equal spacing, the separate **Calibration logs in equal spacing** toggle places each uniquely linked calibration log 0.30 station spacings left of its selected HVSR station (including inactive calibration controls). Only logs within the AOI are shown, using their own elevations and actual interval depths. These horizontal offsets are schematic, not distances. Frequency mode does not display lithology sticks.

Borehole interval elevations use the location DEM elevation first, then a sampled loaded DEM, then the reported log elevation (vertical datum unverified). Logs without any usable surface elevation are omitted from elevation sections but still available in depth mode. Load the appropriate DEM for best coverage. The MGS join checks Borehole ID and County, when available; Wellogic joins on WELLID. The two sources have separate join namespaces and do not overwrite each other. Both exclude ambiguous/unmatched links and invalid depth intervals; it preserves gaps and flags overlapping intervals rather than fabricating or adjusting geology. Calibration matching uses exact Borehole ID, API Number or Wellogic ID, not nearest-neighbor guessing. Among enabled cross-section sources, a uniquely linked MGS log takes precedence over an equivalent Wellogic match for calibration-only and paired sections. Hiding MGS allows a uniquely linked Wellogic log instead; this does not change the HVSR calibration. In all-borehole geographic sections, both source logs remain available; overlapping records across the two databases are not silently deduplicated. The source is identified in the map and section tooltips and join QA. Use **Download join QA** to inspect excluded/overlapping logs.

**Cross-section layers & labels:** Independently toggle normal, active and inactive calibration H/V curves, station baselines, DEM, draft bedrock/drift reference, reported well depth, interpreted bedrock, database/interpreted/detected peaks, peak-to-station guides, station labels and the legend. Independent MGS/Wellogic borehole display, calibration-only filtering, labels and lithology legend are in the adjacent group. Borehole sticks are drawn first, then the H/V curves, with the surface/reference traces above them. These display controls do not change picks, the calibration, station selection or exports (the separate quality filter retains its existing behavior).

**Cross-section click action:** Select **Select peak** to interpret peaks as before. Select **Show on map** and click a station curve, peak, station reference bar or borehole interval to zoom to its actual map location with a highlighted marker. This does not modify picks or selection. Switch back to Select peak to resume interpreting. The locate highlight is noninteractive: use Inspect points to click the highlighted station and open its spectrum. Clear highlight removes only the locator, not the drawn transect.

True-distance sections can display continuous raster profiles and a connected interpreted bedrock line. Raster sampling includes all transect vertices and projected station positions, in addition to a regular sampling grid at the finest loaded native cell size (up to 20,000 regular samples, plus exact vertices and station positions). In elevation mode, open squares on station baselines show the workbook DEM and draft bedrock values under their respective visibility switches. Hover to compare the workbook value with native raster samples at the actual station and on the centerline, plus offset. Differences greater than 1 ft are summarized below the plot as QA notices (not an accuracy criterion). No stored elevations, peak picks, or calculated depths are altered. A finite recorded maximum frequency always corresponds to a positive modeled depth, so the actual spectrum does not extend to zero depth; horizontal H/V deflection also means its upper endpoint is not necessarily on the station baseline. Equal-spacing sections use individual station reference bars, including interpreted bedrock where enabled, rather than connecting stations. Horizontal wiggle deflection represents H/V amplitude, not geographic position.

**Geology overlays and surface styling (v0.34):** In Geology polygon sources, supply the surficial and bedrock shapefiles (or zipped shapefiles) with their matching ArcGIS `.lyrx` unique-value symbology files. The Montcalm defaults look for the four original files in the project root; other locations can be entered directly. GeoPandas is required (install the updated `requirements.txt` from v0.33). Click Load geology; choose an overlay from Map layer. Map and section use the same extracted fill colors. Geology-aware DEM, draft bedrock and interpreted HVSR bedrock lines, including equal-spacing reference bars, now have a 2.8 px colored stroke and a 4.4 px charcoal casing (`#2f2f2f`, 0.8 px visible on each side). Surface outlines are automatic, share the color trace's legend group, and carry no independent hover or pick data. Existing dash styles and geology colors are retained. No outlines are added to H/V traces, borehole sticks, peak markers, workbook QA markers, or reported well-depth guides. This update does not change saved project fields, surface sampling, or interpretation calculations.

### 3. Review and interpret station spectra

Select a station from the map, spectrum dropdown or review controls. Click **Show on map** under the station dropdown to highlight and center its location without changing any peak. The station spectrum remains independently pickable even while the cross-section click action is set to Show on map. Inspect the mean H/V curve and available reference guides. Choose a detected peak or click the spectrum to select a frequency. The original database frequency is retained and can be restored. The full usable spectrum is available; detected maxima are candidates, not confirmed geological interfaces.

### 4. Calibrate the frequency-to-depth equation

In the calibration workspace, inspect the available well controls and check the stations to include in the live power-law fit. The selected interpreted frequency takes precedence over the database peak. The fit requires at least three valid controls spanning distinct frequencies. Explicit Bad data records are not eligible. Use **Custom Equation** to set coefficients manually instead of using the live well fit.

The active equation is:

```text
D = a × f^b
E = station DEM elevation − D
```

Where `D` is calculated depth (ft), `E` is calculated elevation (ft), `f` is frequency (Hz), and `a` and `b` are the calibration coefficients. The live fit minimizes depth residuals, not log-depth residuals. The calibration plot uses logarithmic axes and displays the fitted equation and R².

### 5. Review, save and export

Use **Current cross-section review / Export full database** to compare calculated depths and elevations with draft raster values and reported well controls. Table sorting does not change cross-section order. The Excel export includes the complete input database with additional interpretation and comparison fields, not only the current transect.

Use **Save project** to save session settings and interpretations as JSON. **Load project** restores a saved session using its referenced input paths, including AOI, borehole source paths and display settings; the JSON is not a copy of the source datasets. Older project JSONs without an AOI require a new mapping area before plotting. Keep the underlying data accessible and review paths when moving a project to another computer. Older saved layer settings are migrated to individual toggles; the cross-section click action is not persisted.

## Updating an existing installation

Stop the running application. From the project root, on the `main` branch:

```powershell
git pull origin main
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Restart the application and refresh the browser. Keep local datasets, saved project files and the virtual environment. If Git reports conflicting local modifications, review them before pulling; do not force an overwrite of data.

Version history is maintained through Git commits and release tags rather than separate update instruction files. To list releases:

```powershell
git fetch --tags
git tag --list
```

To inspect a tagged release (with a clean working tree), use `git switch --detach <tag>`; return to current development with `git switch main`.

## Troubleshooting

- **Python not found:** Run `py -0p` to locate installed interpreters. A `Microsoft\WindowsApps\python*.exe` entry may be an execution alias, not a usable base interpreter. Select a working Python installation.
- **Package installation fails in PyCharm:** Use a current IDE version and install requirements directly with the virtual environment's Python executable rather than the IDE's bundled package manager.
- **Application does not launch:** Run `app.py` from standalone PowerShell with `.\.venv\Scripts\python.exe -u app.py` to see the traceback. If the server is running, open the local URL manually.
- **Missing stations or overlays:** Check the configured paths, import QA, coordinate validity and raster CRS/units. A missing DEM does not prevent spectral interpretation but limits DEM profiles.

## Interpretation limitations

HVSR peaks can reflect internal sedimentary impedance contrasts, bedrock or non-geological sources. The empirical calibration is exploratory; a high R² does not establish independent predictive accuracy. Depths calculated outside the frequency range of the calibration controls are extrapolations. Reported well depths are independent controls; plotted well elevations based on the HVSR station DEM are approximate. Draft raster surfaces are reference guides, not validation of a selected resonance.

## Development

`app.py` contains the application layout, callbacks and server; `hvsr_data.py` handles input parsing and calibration; `plots.py` builds spectral and cross-section figures; `spatial.py` handles transect geometry and raster operations; `station_metrics.py` calculates station comparisons; `boreholes.py` handles the borehole join, input QA, spatial index and AOI/corridor caching. The active Leaflet code and styling are embedded in `app.py`; legacy assets are not loaded.

The current release uses a shared canvas for source-specific square/cross borehole map markers (avoiding a separate DOM icon per point) and rebuilds that layer only when the AOI subset changes. It groups borehole segments into one WebGL trace per visible lithology class, caches joins and spatial selections, and avoids oversized canvases. Further optimizations (viewport-only spectral rendering and adaptive visual simplification) may be useful for hundreds of full-resolution HVSR traces. No source data are edited.
