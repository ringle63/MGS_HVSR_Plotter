# MGS HVSR Plotter

A local Python application developed for the Michigan Geological Survey (MGS) to visualize horizontal-to-vertical spectral ratio (HVSR) measurements, interpret resonance frequencies, calibrate frequency-to-depth relationships using borehole controls, and evaluate the bedrock surface along cross sections.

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
├── requirements.txt
└── data/
    ├── HVSR_pts.xlsx
    ├── ascii/
    │   └── *.asc
    └── rasters/
        ├── Montcalm_DEM_ft_10m.tif
        ├── Montcalm_BT_V1_EBK.tif
        └── Montcalm_DT_V1_EBK.tif
```

- **HVSR workbook:** Excel export of the HVSR station table, including unique Field IDs, coordinates, station elevations, peak frequencies, calibration well depths, quality designations and draft raster bedrock elevations. Retain the original database field names or supported aliases.
- **ASCII spectra:** Grilla spectral exports (`.asc`), matched to Field ID using the file header and/or filename. Nested folders are supported. Duplicate Field IDs block import; duplicate or ambiguous spectrum matches require review.
- **Rasters:** Optional local GeoTIFFs for DEM, draft bedrock elevation (BT), and drift thickness (DT). The large DEM is excluded from Git and must be copied locally if needed. Rasters must have valid horizontal coordinate reference systems and consistent vertical units/datums. Select the appropriate raster value units (feet or meters); cross-section elevations and depths are displayed in feet.

## Workflow

### 1. Load data and configure the map

Expand **Data sources — workbook and Grilla spectra**, verify the input paths and click **Load / refresh data**. Check import counts and QA issues for missing or duplicate spectra. Expand **Raster sources — DEM / bedrock / drift thickness**, verify the paths and units, and click **Load rasters**. Use the map controls to select a basemap or raster overlay.

### 2. Build a cross section

- **Drawn transect:** Draw a polyline on the map using vertices or freehand drawing. Adjust the corridor half-width to select nearby stations. True-distance spacing projects stations onto the transect centerline, with distance shown in feet or miles.
- **General transect:** Select stations from the map or station list without drawing a line. Stations are equally spaced, alphabetically ordered by Field ID by default, and can be reordered manually.
- **Display:** Choose frequency, calculated depth or calculated elevation. Adjust trace amplitude, station labels, peak markers, reference overlays and Y-axis bounds. Use Plotly pan and zoom to inspect the section. Blank Y-axis bounds are automatic.

True-distance sections can display continuous raster profiles and a connected interpreted bedrock line. Equal-spacing sections use individual station reference bars, including interpreted bedrock where enabled, rather than connecting stations. Horizontal wiggle deflection represents H/V amplitude, not geographic position.

### 3. Review and interpret station spectra

Select a station from the map, spectrum dropdown or review controls. Inspect the mean H/V curve and available reference guides. Choose a detected peak or click the spectrum to select a frequency. The original database frequency is retained and can be restored. The full usable spectrum is available; detected maxima are candidates, not confirmed geological interfaces.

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

Use **Save project** to save session settings and interpretations as JSON. **Load project** restores a saved session using its referenced input paths; the JSON is not a copy of the source datasets. Keep the underlying data accessible and review paths when moving a project to another computer.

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

`app.py` contains the application layout, callbacks and server; `hvsr_data.py` handles input parsing and calibration; `plots.py` builds spectral and cross-section figures; `spatial.py` handles transect geometry and raster operations; `station_metrics.py` calculates station comparisons.

Planned improvements include large-cross-section rendering performance and borehole lithology sticks with an area-of-interest filter. These are not requirements for the current workflow.
