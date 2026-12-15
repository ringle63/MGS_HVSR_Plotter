"""MGS HVSR Plotter 0.34. Run locally in PyCharm; no database writes."""
from pathlib import Path
import time
import json, base64, math
import numpy as np
import pandas as pd
from flask import Response
from dash import Dash, dcc, html, dash_table, Input, Output, State, ctx, no_update, ClientsideFunction, ALL
from hvsr_data import read_database, load_spectra, eligible_quality, fit_calibration, candidates, norm
from plots import validate_y_limits, spectrum, cross_section, visible_section, CALIBRATION_TRACE_COLOR
from station_metrics import comparison, export_comparison
from spatial import select_section, corridor_geojson, preview, profile, profile_qa, COLORS
from boreholes import load_borehole_sources, filter_stations, polygon
from geology import load_geology_layer, preview_png as geology_preview_png, sample_station_geology, sample_line_geology
# Resolve default data paths relative to the application, not the terminal working directory.
ROOT = Path(__file__).resolve().parent
# Configure Dash and load Leaflet from its CDN. Inline browser resources below bypass legacy asset discovery.
app = Dash(
    __name__,
    title='MGS HVSR Plotter v0.34',
    include_assets_files=False,
    assets_folder=str(ROOT / '_unused_assets_v15'),
    external_scripts=['https://unpkg.com/leaflet@1.9.4/dist/leaflet.js'],
    external_stylesheets=['https://unpkg.com/leaflet@1.9.4/dist/leaflet.css']
)
# Embed UI resources in the page, avoiding versioned assets path and stale CSS/JS.
app.index_string = r"""<!DOCTYPE html>
<html>
<head>
    {%metas%}
    <title>{%title%}</title>
    {%favicon%}
    {%css%}
    <style id="hvsr-v15-style">
/* Base workspace styles and versioned overrides; retain cascade order. */
* {
    box-sizing: border-box;
}

body {
    margin: 0;
    background: #f2f5f7;
    color: #1b2e3c;
    font: 14px system-ui,sans-serif;
}

.shell {
    max-width: 1700px;
    margin: auto;
    padding: 20px;
}

h1 {
    margin: 0;
    font-size: 28px;
}

h3 {
    margin: 0 0 12px;
    font-size: 17px;
}

label {
    display: block;
    font-size: 12px;
    font-weight: 600;
    margin-bottom: 5px;
}

input {
    width: 100%;
    min-height: 34px;
    border: 1px solid #bbc8d0;
    border-radius: 4px;
    padding: 5px;
}

button {
    padding: 9px 14px;
    background: #215d7a;
    color: #fff;
    border: 0;
    border-radius: 5px;
    cursor: pointer;
    font-weight: 600;
    margin: 5px 8px 5px 0;
}

.paths,.controls {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: end;
    margin: 12px 0;
}

.paths .field {
    flex: 1;
    min-width: 230px;
}

.controls .field {
    flex: 1;
    min-width: 120px;
}

.panel {
    background: #fff;
    border: 1px solid #d9e1e5;
    border-radius: 8px;
    padding: 15px;
    margin: 10px 0;
    min-width: 0;
}

.two {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
}

.field {
    min-width: 0;
}

input[type=checkbox] {
    width: auto;
    min-height: 0;
}

pre {
    white-space: pre-wrap;
}

#status {
    padding: 8px 0;
    font-weight: 600;
}

@media (max-width:900px) {
    .two {
        grid-template-columns: 1fr;
    }
}

#leaflet-map {
    height: 510px;
    z-index: 0;
    background: #e5edf1;
}

.draw-tools,.map-coordinate {
    background: white;
    padding: 7px;
    border-radius: 5px;
    box-shadow: 0 1px 5px #888;
    max-width: 230px;
}

.draw-tools button {
    font-size: 11px;
    margin: 2px;
    padding: 6px;
}

.draw-msg {
    font-size: 11px;
    padding: 4px;
}

.leaflet-control-layers label {
    font-weight: 400;
    margin: 0;
}

.leaflet-control-layers input {
    min-height: 0;
    width: auto;
}

.muted {
    color: #526778;
    font-size: 12px;
}

.workflow {
    background: #eaf3f8;
    border-left: 4px solid #2677ab;
    padding: 10px;
    margin: 8px 0;
}

.section-wrap {
    overflow-x: auto;
}

.section-wrap .dash-graph {
    min-width: 850px;
}

.table-wrap {
    overflow: auto;
}

.map-coordinate {
    font-size: 11px;
}

.two {
    grid-template-columns: minmax(0,1.2fr) minmax(0,1fr);
}

#leaflet-map {
    height: 560px;
}

.draw-toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    align-items: center;
    margin: 8px 0;
}

.draw-toolbar button {
    margin: 0;
    padding: 7px 9px;
    font-size: 12px;
}

.draw-toolbar .draw-msg {
    flex-basis: 100%;
    color: #526778;
}

.raster-key {
    padding: 7px 10px;
    background: #f4f7f9;
    border: 1px solid #d9e1e5;
    border-radius: 5px;
    margin: 6px 0;
}

.raster-ramp {
    height: 15px;
    margin: 5px 0;
    border-radius: 2px;
}

.raster-range {
    display: flex;
    justify-content: space-between;
    font-size: 11px;
}

.raster-key small {
    color: #526778;
    font-size: 10px;
}

.station-order {
    display: grid;
    gap: 5px;
    max-height: 300px;
    overflow: auto;
    margin: 10px 0;
}

.order-row {
    display: flex;
    align-items: center;
    gap: 12px;
    border: 1px solid #d4dfe5;
    border-radius: 5px;
    background: #fff;
    padding: 9px;
    cursor: grab;
}

.drag-handle {
    font-size: 20px;
    color: #647989;
    line-height: 1;
}

.order-num {
    color: #647989;
    min-width: 20px;
}

.order-row.dragging {
    opacity: .45;
}

.order-row.drop-before {
    border-top: 3px solid #287fb5;
}

.order-row.drop-after {
    border-bottom: 3px solid #287fb5;
}

summary {
    cursor: pointer;
    font-weight: 600;
    padding: 8px 0;
}

.peak-bubbles {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
}

.peak-bubble {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0;
    padding: 9px 12px;
    color: #213b50;
    background: #fff;
    border: 1px solid #b9cbd7;
    border-radius: 12px;
    text-align: left;
    font-weight: 500;
}

.peak-bubble:hover {
    background: #f0f7fb;
}

.peak-bubble.selected {
    background: #e4f1f9;
    border-color: #2677ab;
    box-shadow: inset 0 0 0 1px #2677ab;
}

.peak-bubble small,.peak-metric small {
    display: block;
    color: #526778;
    font-weight: 400;
    font-size: 11px;
}

.bubble-dot {
    color: #2677ab;
    font-size: 17px;
}

.peak-metrics {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    margin-top: 14px;
}

.peak-metric {
    background: #f4f7f9;
    padding: 10px;
    border-radius: 5px;
}

.peak-metric strong {
    display: block;
    font-size: 18px;
    margin-top: 4px;
}

/* v0.7: no in-map drawing/layer controls, native radio cards, pointer sorting */

.map-layer-toolbar {
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
    margin: 8px 0 12px;
}

.map-layer-toolbar label {
    flex: 1;
    min-width: 120px;
}

.map-layer-toolbar select {
    display: block;
    width: 100%;
    padding: 7px;
    border: 1px solid #bbc8d0;
    border-radius: 5px;
    background: white;
    color: #1b2e3c;
    margin-top: 4px;
}

.draw-toolbar {
    padding: 8px;
    background: #f4f7f9;
    border: 1px solid #d9e1e5;
    border-radius: 6px;
}

.raster-ramp {
    height: 23px;
    border: 1px solid #83939d;
}

.raster-key {
    margin-top: 10px;
}

.raster-range {
    font-variant-numeric: tabular-nums;
}

.drag-handle {
    touch-action: none;
    user-select: none;
    cursor: grab;
    color: #354b5c;
    background: #e9eff3;
    border: 1px solid #c2d0d9;
    margin: 0;
    padding: 5px 9px;
    border-radius: 4px;
    font-size: 21px;
}

.dragging .drag-handle {
    cursor: grabbing;
}

.order-row {
    cursor: default;
    user-select: none;
}

.order-row.drop-before {
    border-top: 3px solid #0072af;
}

.order-row.drop-after {
    border-bottom: 3px solid #0072af;
}

.peak-bubbles {
    display: grid;
    grid-template-columns: repeat(auto-fit,minmax(155px,1fr));
    gap: 9px;
}

.peak-bubbles label.peak-bubble {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 65px;
    margin: 0;
    padding: 10px 11px;
    background: white;
    color: #1b2e3c;
    border: 1px solid #a8bac7;
    border-radius: 10px;
    cursor: pointer;
}

.peak-bubbles label.peak-bubble:hover {
    background: #f0f7fb;
}

.peak-bubbles label.peak-bubble:has(input:checked) {
    background: #e2f1ff;
    border: 2px solid #0872b1;
    padding: 9px 10px;
    box-shadow: 0 0 0 1px #0872b1;
}

.peak-bubbles .peak-radio {
    width: 18px;
    height: 18px;
    min-height: 0;
    flex: none;
    margin: 0;
    accent-color: #0872b1;
    cursor: pointer;
}

.peak-label {
    display: grid;
    gap: 4px;
}

.peak-label strong {
    font-size: 15px;
}

.peak-label small {
    font-size: 11px;
    line-height: 1.4;
}

.peak-metrics {
    grid-template-columns: repeat(2,minmax(0,1fr));
    gap: 10px;
}

.peak-metric small,.peak-metric strong {
    display: block;
}

.peak-metric strong {
    font-variant-numeric: tabular-nums;
}

/* v0.16 compact desktop workspace; loaded inline independently of asset discovery. */

body {
    font: 13px/1.35 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
    margin: 0;
    background: #f2f5f7;
    color: #1b2e3c;
}

.shell {
    width: 100%;
    max-width: 1800px;
    padding: 12px 16px;
    margin: 0 auto;
}

.shell h1 {
    font-size: 23px;
    line-height: 1.2;
    margin: 0;
}

.shell h3 {
    font-size: 15px;
    margin: 0 0 8px;
}

.shell h4 {
    font-size: 12px;
    margin: 7px 0 5px;
}

.shell p {
    margin: 5px 0 8px;
}

.shell label {
    font-size: 11px;
    margin-bottom: 3px;
}

.shell .panel {
    padding: 10px 12px;
    margin: 7px 0;
    border-radius: 6px;
}

.shell .two {
    grid-template-columns: minmax(0,1.12fr) minmax(0,1fr);
    gap: 10px;
    align-items: start;
}

.shell .paths,.shell .controls {
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    gap: 7px 9px;
    margin: 5px 0 7px;
}

.shell .paths .field {
    min-width: 210px;
    flex: 1 1 210px;
}

.shell .controls .field {
    min-width: 105px;
    flex: 1 1 105px;
}

.shell .field label {
    white-space: normal;
    line-height: 1.2;
}

.shell input:not([type=radio]):not([type=checkbox]) {
    min-height: 28px;
    padding: 3px 6px;
    font: inherit;
}

.shell input[type=radio],.shell input[type=checkbox] {
    width: auto;
    min-height: 0;
    accent-color: #1673a5;
}

.shell button {
    font: 600 12px system-ui;
    padding: 6px 9px;
    margin: 0;
    border-radius: 4px;
    min-height: 27px;
}

.shell button:disabled {
    opacity: .5;
    cursor: default;
}

.shell .Select-control {
    height: 30px;
    min-height: 30px;
}

.shell .Select-placeholder,.shell .Select-value {
    line-height: 28px !important;
}

.shell .Select-input {
    height: 28px;
}

.shell .dash-dropdown {
    min-width: 0;
    font-size: 12px;
}

.shell .dash-dropdown input {
    width: auto !important;
}

.shell .dash-input {
    max-width: 100%;
}

.shell .settings {
    background: #fff;
    border: 1px solid #d9e1e5;
    border-radius: 5px;
    margin: 6px 0;
    padding: 2px 10px;
}

.shell summary {
    font-size: 12px;
    padding: 5px 0;
    cursor: pointer;
}

.shell .settings[open] {
    padding-bottom: 8px;
}

.shell #status,.shell #rasterstatus {
    padding: 3px 0;
    font-size: 12px;
}

.shell #rasterstatus {
    color: #526778;
}

.shell .muted {
    font-size: 11px;
    line-height: 1.35;
}

.shell .workflow {
    font-size: 12px;
    padding: 6px 8px;
    margin: 5px 0;
    border-left-width: 3px;
}

.shell #leaflet-map {
    height: clamp(330px,43vh,460px);
    width: 100%;
    background: #e5edf1;
    z-index: 0;
}

.shell .draw-toolbar {
    margin: 4px 0;
    padding: 4px;
    gap: 4px;
}

.shell .draw-toolbar button {
    font-size: 11px;
    min-height: 24px;
    padding: 4px 7px;
}

.shell .draw-toolbar .draw-msg {
    padding: 1px 3px;
    font-size: 10px;
}

.shell .map-layer-toolbar {
    gap: 8px;
    margin: 4px 0 6px;
}

.shell .map-layer-toolbar label {
    margin: 0;
}

.shell .map-layer-toolbar select {
    font: inherit;
    padding: 4px 6px;
    margin-top: 2px;
    min-height: 28px;
}

.shell .map-coordinate {
    font-size: 10px;
    padding: 4px;
}

.shell .raster-key {
    padding: 5px 7px;
    margin: 5px 0;
}

.shell .raster-key strong {
    font-size: 11px;
}

.shell .raster-ramp {
    height: 13px;
    margin: 3px 0;
}

.shell .raster-range {
    font-size: 10px;
}

.shell .raster-key small {
    font-size: 10px;
}

.shell .station-order {
    max-height: 200px;
    gap: 3px;
    margin: 5px 0;
}

.shell .order-row {
    padding: 3px 7px;
    gap: 8px;
    font-size: 12px;
}

.shell .drag-handle {
    font-size: 17px;
    min-height: 24px;
    padding: 2px 7px;
    color: #354b5c;
    background: #e9eff3;
    border: 1px solid #c2d0d9;
    touch-action: none;
    cursor: grab;
}

.shell .peak-bubbles {
    grid-template-columns: repeat(auto-fit,minmax(130px,1fr));
    gap: 5px;
}

.shell .peak-bubbles label.peak-bubble {
    min-height: 42px;
    padding: 5px 7px;
    gap: 6px;
    border-radius: 6px;
    line-height: 1.2;
}

.shell .peak-bubbles label.peak-bubble:has(input:checked) {
    padding: 4px 6px;
    border: 2px solid #0872b1;
    background: #e2f1ff;
    box-shadow: none;
}

.shell .peak-bubbles .peak-radio {
    width: 14px;
    height: 14px;
    flex: none;
    margin: 0;
}

.shell .peak-label {
    gap: 2px;
    min-width: 0;
}

.shell .peak-label strong {
    font-size: 12px;
    line-height: 1.2;
}

.shell .peak-label small {
    font-size: 10px;
    line-height: 1.2;
    white-space: normal;
}

.shell .peak-metrics {
    grid-template-columns: repeat(4,minmax(0,1fr));
    gap: 5px;
    margin-top: 7px;
}

.shell .peak-metric {
    padding: 6px;
    border-radius: 4px;
}

.shell .peak-metric small {
    font-size: 10px;
    line-height: 1.2;
}

.shell .peak-metric strong {
    font-size: 15px;
    margin-top: 3px;
    line-height: 1.2;
    white-space: nowrap;
}

.shell #spectrum-flags,.shell #flags,.shell #bh-flags label,.shell #bh-map-flags label { display:inline-flex; align-items:center; gap:5px; margin:3px 10px 3px 0; font-weight:400; }
.shell #lock-b {
    display: flex;
    flex-wrap: wrap;
    gap: 3px 10px;
    align-items: center;
}

.shell #spectrum-flags label,.shell #flags label,.shell #lock-b label {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    margin: 0;
    font-weight: 400;
    font-size: 11px;
}

.shell #lock-b {
    padding: 4px 0 7px;
}

.shell .section-wrap .dash-graph {
    min-width: 0;
}

.shell #sectionstatus,.shell #approvalstatus {
    font-size: 11px;
    color: #526778;
    margin-top: 4px;
}

.shell .calibration-body {
    display: grid;
    grid-template-columns: minmax(0,1.65fr) minmax(0,1fr);
    gap: 12px;
    align-items: start;
}

.shell .calibration-body>* {
    min-width: 0;
}

.shell .dash-table-container {
    font-size: 11px;
}

.shell .dash-table-container .dash-spreadsheet-container {
    max-width: 100%;
}

.shell .dash-table-container td,.shell .dash-table-container th {
    line-height: 1.2 !important;
}

.shell .dash-table-container input[type=checkbox] {
    width: 13px;
    height: 13px;
}

.shell .footer-note {
    font-size: 11px;
    color: #526778;
}

.shell .asset-check {
    font-size: 10px;
    color: #526778;
    margin-top: 3px;
}

@media (max-width:1000px) {
    .shell .two,.shell .calibration-body {
        grid-template-columns: minmax(0,1fr);
    }

    .shell .peak-metrics {
        grid-template-columns: repeat(2,minmax(0,1fr));
    }
}

@media (min-width:1001px) and (max-width:1300px) {
    .shell .peak-metrics {
        grid-template-columns: repeat(2,minmax(0,1fr));
    }

    .shell .calibration-body {
        grid-template-columns: minmax(0,1fr);
    }
}

@media print {
    .shell {
        max-width: none;
        padding: 0;
    }

    .shell .two,.shell .calibration-body {
        grid-template-columns: 1fr 1fr;
        gap: 8px;
    }

    .shell .panel {
        break-inside: avoid;
    }

    .shell .settings {
        display: none;
    }

    .shell #leaflet-map {
        height: 280px;
    }

    .shell .draw-toolbar,.shell .map-layer-toolbar {
        display: none;
    }

    .shell .peak-metrics {
        grid-template-columns: repeat(2,minmax(0,1fr));
    }

    .shell .section-wrap {
        overflow: visible;
    }

    body {
        -webkit-print-color-adjust: exact;
        print-color-adjust: exact;
    }
}

.shell .equation-controls {
    display: grid;
    grid-template-columns: minmax(120px,1.3fr) minmax(120px,1fr) minmax(120px,1fr) minmax(140px,1fr) minmax(120px,1fr);
    gap: 10px;
    align-items: start;
}

.shell .equation-controls .field {
    min-width: 0;
}

.shell .equation-controls .rc-slider {
    margin: 4px 10px 0;
}

.shell .project-bar {
    display: flex;
    gap: 8px;
    align-items: center;
    flex-wrap: wrap;
    margin: 5px 0 8px;
}

.shell .project-bar button {
    margin: 0;
}

.shell .map-key {
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
    font-size: 11px;
    margin: 3px 0;
}

.shell .map-key b {
    font-size: 15px;
}

.shell .map-key span {
    white-space: nowrap;
}

@media (max-width:1000px) {
    .shell .equation-controls {
        grid-template-columns: repeat(2,minmax(0,1fr));
    }
}

.shell .import-counts {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 15px;
    align-items: center;
}

.shell .import-counts span {
    white-space: nowrap;
}

.shell .import-counts b {
    font-variant-numeric: tabular-nums;
}

.well-triangle {
    background: none;
    border: 0;
}

.shell .equation-controls {
    grid-template-columns: repeat(auto-fit,minmax(115px,1fr));
}

.shell .map-key span {
    white-space: nowrap;
}

.station-comparison {
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 3px;
    font-size: 11px;
    table-layout: fixed;
    font-variant-numeric: tabular-nums;
}

.station-comparison th,.station-comparison td {
    padding: 5px 4px;
    border-bottom: 1px solid #dce5eb;
    vertical-align: top;
    text-align: right;
    overflow-wrap: anywhere;
}

.station-comparison th:first-child,.station-comparison td:first-child {
    text-align: left;
    width: 24%;
}

.station-comparison thead th {
    background: #e9f1f5;
    font-weight: 600;
    color: #213b50;
}

.station-comparison tbody tr:nth-child(even) {
    background: #f5f8fa;
}

.station-comparison td small {
    display: block;
    font-size: 10px;
    color: #536978;
    line-height: 1.25;
}

.comparison-note {
    font-size: 10px;
    color: #526778;
    margin: 3px 0 6px;
}

.shell .draw-toolbar button.map-mode {
    background: #fff;
    color: #215d7a;
    border: 1px solid #a8bac7;
}

.shell .draw-toolbar button.map-mode[aria-pressed="true"] {
    background: #215d7a;
    color: #fff;
    border-color: #215d7a;
}

.shell .draw-toolbar button.map-action {
    background: #e8eff3;
    color: #215d7a;
    border: 1px solid #b5c7d2;
}

.shell .draw-toolbar button:disabled {
    opacity: .45;
    cursor: default;
}

.shell .map-key .selected-key {
    display: inline-block;
    width: 11px;
    height: 11px;
    border: 2px solid #f59e0b;
    border-radius: 50%;
    margin-right: 3px;
    vertical-align: -1px;
}

#y-limit-controls .field {
    flex: 0 1 130px;
    min-width: 105px;
}

#y-limit-controls .muted {
    padding-bottom: 6px;
}
    .section-control-groups {display:grid;gap:8px;margin:8px 0 10px;}
    .section-control-group {border:1px solid #d9e1e5;border-radius:6px;background:#f7f9fa;padding:10px 12px;min-width:0;}
    .section-control-group > strong {display:block;font-size:12px;margin-bottom:8px;}
    .section-control-grid {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px 14px;align-items:start;}
    .section-control-grid.axis-controls {grid-template-columns:repeat(3,minmax(0,1fr)) repeat(2,minmax(75px,.55fr));}
    .section-control-grid .field {min-width:0;}
    .section-control-grid .rc-slider {margin:5px 10px 0;}
    .shell .section-control-grid #custom-equation {padding-top:21px;}
    .section-layers {border:1px solid #d9e1e5;border-radius:6px;padding:10px 12px;margin:10px 0;background:#f7f9fa;}
    .shell .section-layers .layer-columns {display:grid;grid-template-columns:minmax(0,1fr);gap:12px;}
    .shell .section-layers #flags {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));grid-template-rows:repeat(4,auto);grid-auto-flow:column;gap:3px 14px;align-items:start;margin:0;}
    .shell .section-layers #flags > label,.shell .section-layers #bh-flags > label {display:flex;align-items:center;gap:6px;font-weight:400;font-size:12px;margin:0;padding:4px 0;min-width:0;white-space:normal;}
    .shell .section-layers input[type=checkbox] {flex:0 0 auto;margin:0;}
    .shell .section-layers #flags > label:nth-child(4n+1) {position:relative;padding-top:24px;}
    .shell .section-layers #flags > label:nth-child(4n+1)::before {position:absolute;left:0;top:2px;font-weight:700;font-size:12px;color:#304858;}
    .shell .section-layers #flags > label:nth-child(1)::before {content:'HVSR traces';}
    .shell .section-layers #flags > label:nth-child(5)::before {content:'Reference surfaces';}
    .shell .section-layers #flags > label:nth-child(9)::before {content:'Peak markers';}
    .shell .section-layers #flags > label:nth-child(13)::before {content:'Labels & display';}
    .shell .section-layers .layer-columns > div + div {border-top:1px solid #d9e1e5;padding-top:10px;}
    .shell .section-layers #bh-flags {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:3px 14px;}
    .shell .section-layers .layer-columns > div + div > .field {max-width:240px;margin-top:8px;}
    .layer-columns strong {display:block;margin-bottom:5px;font-size:12px;}
    .section-actions {display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:7px 0;}
    .section-actions label {display:inline-flex;gap:5px;align-items:center;margin-right:14px;}
    .bh-square, .well-triangle {background:none;border:0;}
    @media(max-width:1000px) {
        .shell .section-layers #flags {grid-template-columns:repeat(2,minmax(0,1fr));grid-template-rows:repeat(8,auto);}
        .section-control-grid.axis-controls {grid-template-columns:repeat(3,minmax(0,1fr));}
    }
    @media(max-width:620px) {
        .shell .section-layers #flags {grid-template-columns:1fr;grid-template-rows:none;grid-auto-flow:row;}
        .shell .section-layers #bh-flags,.section-control-grid,.section-control-grid.axis-controls {grid-template-columns:1fr;}
        .shell .section-control-grid #custom-equation {padding-top:0;}
    }
    /* v0.25: compact, independent workspace and option disclosures. */
    .shell .two {align-items:start;}
    .shell .workspace-panel {min-width:0; padding:6px 12px;}
    .shell .workspace-panel > summary.workspace-title {font-size:17px; font-weight:700; padding:6px 0;}
    .workspace-content {min-width:0;}
    .shell .section-control-group, .shell .section-layers {padding:5px 12px;}
    .shell .section-control-group[open], .shell .section-layers[open] {padding-bottom:10px;}
    .shell .section-control-group > summary, .shell .section-layers > summary {font-weight:700; font-size:12px; padding:5px 0;}
    .shell .section-control-group[open] > summary, .shell .section-layers[open] > summary {margin-bottom:6px;}
    .section-action-group #section-action {margin:2px 0 5px;}
    /* v0.27: master cross-section options disclosure; nested groups retain state. */
    .shell .section-options {margin:8px 0 10px; background:#fff;}
    .shell .section-options > summary {font-size:13px;}
    .shell .section-options .section-control-groups {margin-top:0;}
    .shell .section-options > .section-action-group {margin-bottom:0;}
    /* A locate highlight is decoration only. Never put a canvas in a high-z pane. */
    #leaflet-map .hvsr-focus-pane,
    #leaflet-map .hvsr-focus-pane *,
    #leaflet-map .hvsr-focus-icon {pointer-events:none !important;}
    .hvsr-focus-icon {background:transparent; border:0;}
    .hvsr-focus-ring {width:28px;height:28px;border:3px solid #00a2ef;
        border-radius:50%;box-shadow:0 0 0 1px #fff;}
    .hvsr-focus-label {position:absolute;bottom:32px;left:50%;transform:translateX(-50%);
        background:#fff;color:#1b2e3c;border:1px solid #9fb4c1;border-radius:3px;
        padding:3px 6px;white-space:nowrap;font-size:11px;font-weight:600;}
    </style>
</head>
<body>
    {%app_entry%}
    <footer>
        {%config%}
        {%scripts%}
        <script id="hvsr-v08-interactions">
/* Native disclosures retain component state. Recompute chart/map size after reopening. */
function hvsrOpenWorkspace(el) {
    const panel = el?.closest('details.workspace-panel');
    if (panel && !panel.open) panel.open = true;
}
function hvsrResizeWorkspace(panel) {
    requestAnimationFrame(() => {
        if (!panel.open) return;
        const mapEl = panel.querySelector('#leaflet-map');
        const s = mapEl?._hvsr;
        if (s && mapEl.clientWidth > 0) {
            s.map.invalidateSize({pan:false});
            if (s.pendingAreaFit) {
                s.map.fitBounds(s.pendingAreaFit, {padding:[25,25]});
                s.pendingAreaFit = null;
            }
        }
        if (window.Plotly?.Plots?.resize) {
            panel.querySelectorAll('.js-plotly-plot').forEach(g => {
                if (g.clientWidth > 0 && g.clientHeight > 0) {
                    Promise.resolve().then(() => window.Plotly.Plots.resize(g)).catch(() => {});
                }
            });
        }
    });
}
document.addEventListener('toggle', event => {
    if (event.target.matches?.('details.workspace-panel') && event.target.open)
        hvsrResizeWorkspace(event.target);
}, true);
/* Leaflet map, local Dash state bridge. Vertices are [longitude, latitude]. */
window.dash_clientside = Object.assign({}, window.dash_clientside, {
    hvsr: {
        map: function (payload) {
            if (!payload)
                return window.dash_clientside.no_update;
            const el = document.getElementById('leaflet-map');
            if (!el || !window.L)
                return 'Map library unavailable; check internet connection and reload.';
            let s = el._hvsr;
            // Initialize Leaflet only once; subsequent Dash payloads refresh existing layers.
            if (!s) {
                el.replaceChildren();
                const map = L.map(el, {
                    preferCanvas: true
                }).setView([43.3, -85.1], 9);
                map.createPane('rasterPane');
                map.getPane('rasterPane').style.zIndex = 350;
                map.createPane('boreholePane');
                map.getPane('boreholePane').style.zIndex = 390;
                // Unlike a CircleMarker in tooltipPane, this pane contains only noninteractive DOM.
                const focusPane = map.createPane('hvsrFocusPane');
                focusPane.style.zIndex = 625;
                focusPane.style.pointerEvents = 'none';
                focusPane.classList.add('hvsr-focus-pane');
                // Draw source-specific borehole symbols on one canvas instead of thousands of DOM icons.
                // Leaflet 1.9.4 Canvas exposes the path context and fill/stroke helpers used here.
                const boreholeRenderer = L.canvas({pane:'boreholePane', padding:0.15});
                const BoreholeSymbol = L.CircleMarker.extend({
                    _updatePath: function () {
                        const r = this._renderer, p = this._point, size = this._radius;
                        if (!r._drawing || this._empty()) return;
                        const c = r._ctx;
                        c.beginPath();
                        if (this.options.sourceShape === 'cross') {
                            // Filled plus: visibly distinct from HVSR circles, diamonds and triangles.
                            const w = Math.max(1.5, size * .40), x = p.x, y = p.y;
                            const vertices = [[-w,-size],[w,-size],[w,-w],[size,-w],
                                [size,w],[w,w],[w,size],[-w,size],[-w,w],[-size,w],[-size,-w],[-w,-w]];
                            c.moveTo(x+vertices[0][0], y+vertices[0][1]);
                            for (const v of vertices.slice(1)) c.lineTo(x+v[0], y+v[1]);
                            c.closePath();
                        } else {
                            c.rect(p.x-size, p.y-size, 2*size, 2*size);
                        }
                        r._fillStroke(c, this);
                    }
                });
                const osm = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
                    attribution: '© OpenStreetMap contributors',
                    maxZoom: 19
                });
                const imagery = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
                    attribution: 'Esri, Maxar, Earthstar Geographics and GIS User Community',
                    maxZoom: 19
                });
                const labels = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}', {
                    attribution: 'Esri reference labels',
                    pane: 'overlayPane',
                    maxZoom: 19
                });
                const topo = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}', {
                    attribution: 'Esri and contributors',
                    maxZoom: 19
                });
                const hybrid = L.layerGroup([imagery, labels]);
                topo.addTo(map);
                const basemaps = {
                    'Topographic': topo,
                    'Imagery / hybrid': hybrid,
                    'OpenStreetMap': osm
                };
                L.control.scale({
                    imperial: true,
                    metric: true
                }).addTo(map);
                const group = L.layerGroup().addTo(map), lineGroup = L.layerGroup().addTo(map), sketch = L.polyline([], {
                    color: '#e33e38',
                    weight: 3,
                    dashArray: '6 4'
                }).addTo(map);
                s = el._hvsr = {
                    map,
                    basemaps,
                    group,
                    lineGroup,
                    sketch,
                    vertices: [],
                    drawing: false,
                    free: false,
                    dragging: false,
                    points: [],
                    overlays: {},
                    rev: null,
                    activeRaster: "none",
                    activeBase: "Topographic",
                    mode: payload.path?.length > 1 ? "inspect" : "select",
                    general: [...(payload.general || [])],
                    path: [...(payload.path || [])],
                    corridorSelected: [],
                    corridorGeometry: null,
                    corridorReady: false,
                    markers: new Map(),
                    allIds: payload.all_ids || [],
                    aoi: payload.aoi || [],
                    areaDrawing: false,
                    aoiGroup: L.layerGroup().addTo(map),
                    boreholeGroup: L.layerGroup().addTo(map),
                    boreholeRenderer, BoreholeSymbol, boreholeSignature: null,
                    areaRevision: null
                };
                const coord = L.control({
                    position: 'bottomleft'
                });
                coord.onAdd = () => {
                    let d = L.DomUtil.create('div', 'map-coordinate');
                    d.textContent = 'Longitude / latitude (°)';
                    s.coord = d;
                    return d;
                };
                coord.addTo(map);
                const set = (id, data) => window.dash_clientside.set_props(id, {
                    data
                });
                // Snap clicks to a nearby station in screen pixels, independently of map zoom.
                function snap(ll) {
                    let best = 15, result = ll;
                    const p = map.latLngToContainerPoint(ll);
                    for (const st of s.points) {
                        const q = L.latLng(st.lat, st.lon), d = p.distanceTo(map.latLngToContainerPoint(q));
                        if (d < best) {
                            best = d;
                            result = q;
                        }
                    }
                    return result;
                }
                // Store longitude first for the Python geometry bridge; Leaflet expects latitude first.
                function add(ll) {
                    if (!s.areaDrawing) ll = snap(ll);
                    const v = [ll.lng, ll.lat];
                    const last = s.vertices.at(-1);
                    if (!last || last[0] !== v[0] || last[1] !== v[1])
                        s.vertices.push(v);
                    updateSketch();
                }
                function updateSketch() {
                    const v = s.vertices.map(p => [p[1], p[0]]);
                    if (s.areaDrawing && v.length >= 3) v.push(v[0]);
                    sketch.setLatLngs(v);
                }
                const bridge = (id, props) => window.dash_clientside.set_props(id, props);
                const hasPath = () => s.path.length > 1;
                const geometryKey = vertices => JSON.stringify(vertices || []);
                // The Dash path store is authoritative. A delayed payload must never erase
                // the current path or attach a corridor calculated for an older path.
                s.renderSection = () => {
                    s.lineGroup.clearLayers();
                    if (!hasPath()) return;
                    if (s.corridorGeometry) L.geoJSON(s.corridorGeometry, {
                        interactive: false, style: {color:'#e69b38', weight:1, fillOpacity:.15}
                    }).addTo(s.lineGroup);
                    L.polyline(s.path.map(p => [p[1], p[0]]), {
                        color:'#d5443e', weight:3, interactive:false
                    }).addTo(s.lineGroup);
                    s.group.eachLayer(m => {
                        if (typeof m.bringToFront === 'function') m.bringToFront();
                    });
                };
                function applyPath(path) {
                    const next = Array.isArray(path) ? path.slice() : [];
                    if (geometryKey(next) === geometryKey(s.path)) return false;
                    s.path = next;
                    s.corridorGeometry = null;
                    s.corridorSelected = [];
                    s.corridorReady = false;
                    s.renderSection();
                    return true;
                }
                function replacePath(path) {
                    applyPath(path);
                    set('path', s.path.slice());
                }
                // Clearing a highlight never changes drawing, selection, or peak state.
                s.clearFocus = () => {
                    if (s.focusMarker) map.removeLayer(s.focusMarker);
                    s.focusMarker = null;
                    if (s.buttons?.['clear-focus']) s.buttons['clear-focus'].disabled = true;
                };
                s.receiveCorridor = payload => {
                    if (!hasPath() || geometryKey(s.path) !== geometryKey(payload.path) ||
                        geometryKey(s.aoi) !== geometryKey(payload.aoi)) return;
                    s.corridorGeometry = payload.corridor || null;
                    s.corridorSelected = Array.isArray(payload.selected) ? payload.selected.slice() : [];
                    s.corridorReady = true;
                };
                s.wellIcon = (st, selected) => L.divIcon({
                    className: 'well-triangle',
                    html: `<svg width="28" height="28" viewBox="0 0 28 28">${selected ? '<circle cx="14" cy="14" r="12.5" fill="none" stroke="#f59e0b" stroke-width="2.4"/>' : ''}<path d="${st.active ? 'M14 5 L23 22 H5 Z' : 'M14 5 L23 14 L14 23 L5 14 Z'}" fill="${st.active ? '#42e579' : '#e4b5ff'}" stroke="${st.active ? '#17452b' : '#5d2683'}" stroke-width="2.3" stroke-linejoin="round"/></svg>`,
                    iconSize: [28, 28],
                    iconAnchor: [14, 14]
                });
                // Update selection outlines independently of the well calibration symbol color.
                s.refreshSelection = () => {
                    const chosen = new Set(hasPath() ? s.corridorSelected : s.general);
                    for (const [id, { st, m }] of s.markers) {
                        const yes = chosen.has(id);
                        if (st.well)
                            m.setIcon(s.wellIcon(st, yes));
                        else {
                            m.setStyle({
                                color: yes ? '#f59e0b' : '#fff',
                                weight: yes ? 2.5 : 1
                            });
                            m.setRadius(yes ? 6 : 5);
                        }
                        const tip = document.createElement('span');
                        tip.textContent = `${st.id} | ${yes ? 'Included' : 'Not included'} | ${st.active ? 'Active calibration well pair' : st.well ? 'Calibration well station' : 'HVSR station'} | ${st.quality} | ${st.loaded ? 'Spectrum loaded' : 'No matched spectrum'} | ${st.lat.toFixed(5)}, ${st.lon.toFixed(5)}`;
                        m.setTooltipContent(tip);
                    }
                };
                function updateTools() {
                    if (!s.msg)
                        return;
                    for (const [key, b] of Object.entries(s.buttons)) {
                        if (key === 'select' || key === 'inspect')
                            b.setAttribute('aria-pressed', String(!s.drawing && s.mode === key));
                        if (['undo', 'finish', 'cancel'].includes(key))
                            b.disabled = !s.drawing;
                        if (['all', 'none', 'draw', 'free', 'select', 'inspect'].includes(key))
                            b.disabled = s.drawing || s.aoi.length < 3;
                        if (key === 'convert') b.disabled = s.drawing || !hasPath() || !s.corridorReady;
                        if (key === 'clear-focus') b.disabled = !s.focusMarker;
                        if (key === 'aoi') b.disabled = s.drawing;
                        if (key === 'clear-aoi') b.disabled = s.drawing || !s.aoi.length;
                    }
                    s.msg.textContent = s.drawing ? (s.areaDrawing ? 'Click polygon vertices, then Finish to define the mapping area.' : s.free ? 'Drag to sketch, then Finish.' : 'Click vertices or stations, then Finish.') : (s.aoi.length < 3 ? 'First draw a mapping area polygon.' : s.mode === 'select' ? 'Click stations to add/remove them or draw a transect.' : 'Click stations to inspect their spectrum without changing the section.');
                }
                s.updateTools = updateTools;
                function start(free, area = false) {
                    if (!area && s.aoi.length < 3) return;
                    s.clearFocus();
                    s.areaDrawing = area;
                    s.drawing = true;
                    s.free = free;
                    s.vertices = [];
                    sketch.setLatLngs([]);
                    map.getContainer().style.cursor = 'crosshair';
                    map.doubleClickZoom.disable();
                    if (free)
                        map.dragging.disable();
                    else
                        map.dragging.enable();
                    updateTools();
                }
                function end(commit) {
                    if (commit && new Set(s.vertices.map(v => v.join(','))).size < (s.areaDrawing ? 3 : 2)) {
                        s.msg.textContent = s.areaDrawing ? 'Add at least three distinct polygon vertices.' : 'Add at least two distinct vertices before finishing.';
                        return;
                    }
                    if (commit && s.areaDrawing) {
                        s.aoi = s.vertices.slice();
                        s.mode = 'select';
                        replacePath([]);
                        replaceGeneral([]);
                        bridge('station', {value: null});
                        set('aoi', s.aoi);
                    } else if (commit) {
                        s.mode = 'inspect';
                        replacePath(s.vertices.slice());
                        bridge('spacing', {value: 'distance'});
                    }
                    s.areaDrawing = false;
                    s.drawing = false;
                    s.dragging = false;
                    s.free = false;
                    s.vertices = [];
                    sketch.setLatLngs([]);
                    map.dragging.enable();
                    map.doubleClickZoom.enable();
                    map.getContainer().style.cursor = '';
                    updateTools();
                }
                function replaceGeneral(ids) {
                    s.general = [...new Set(ids)];
                    bridge('general', {
                        value: s.general.slice()
                    });
                    s.refreshSelection();
                }
                // Inspection and location never convert a geographic transect to manual mode.
                // Selecting the mode alone is also safe; conversion is a separate action.
                function selectMode() {
                    end(false);
                    s.clearFocus();
                    if (hasPath()) {
                        s.mode = 'inspect';
                        updateTools();
                        s.msg.textContent = 'Drawn transect retained. Use “Use corridor stations as manual” to convert to an editable, equally spaced selection.';
                        return;
                    }
                    s.mode = 'select';
                    updateTools();
                }
                function convertMode() {
                    if (!hasPath() || !s.corridorReady) return;
                    const ids = s.corridorSelected.slice();
                    s.clearFocus();
                    replacePath([]);
                    s.mode = 'select';
                    replaceGeneral(ids);
                    updateTools();
                }
                function changeAll(ids) {
                    if (hasPath()) {
                        s.msg.textContent = 'Drawn transect retained. Convert it to manual selection or clear the section first.';
                        return;
                    }
                    selectMode();
                    replaceGeneral(ids);
                }
                s.syncSelection = (ids, path) => {
                    const wasDrawn = hasPath();
                    s.general = Array.isArray(ids) ? ids.slice() : [];
                    const changed = applyPath(path);
                    if (changed && !s.drawing) {
                        if (hasPath()) s.mode = 'inspect';
                        else if (wasDrawn) s.mode = 'select';
                    }
                    // Reuse a matching payload if its callback arrived before this store sync.
                    if (s.lastPayload) s.receiveCorridor(s.lastPayload);
                    s.renderSection();
                    s.refreshSelection();
                    updateTools();
                };
                const box = document.getElementById('draw-toolbar');
                box.replaceChildren();
                box.className = 'draw-toolbar';
                s.buttons = {};
                for (const [key, name, fn, cls] of [
                    ['aoi', 'Draw mapping area', () => start(false, true), 'map-action'],
                    ['clear-aoi', 'Clear mapping area', () => {
                        end(false);
                        s.aoi = []; s.mode = 'select';
                        s.clearFocus(); replacePath([]); s.aoiGroup.clearLayers();
                        replaceGeneral([]); bridge('station', {value: null}); set('aoi', []);
                        updateTools();
                    }, 'map-action'],
                    ['select', 'Select points', selectMode, 'map-mode'],
                    ['convert', 'Use corridor stations as manual', convertMode, 'map-action'],
                    ['inspect', 'Inspect points', () => {
                            end(false);
                            s.mode = 'inspect';
                            s.clearFocus();
                            updateTools();
                        }, 'map-mode'],
                    ['clear-focus', 'Clear highlight', () => s.clearFocus(), 'map-action'],
                    ['none', 'Deselect all', () => changeAll([]), 'map-action'],
                    ['all', 'Select all', () => changeAll(s.allIds), 'map-action'],
                    ['draw', 'Draw vertices', () => start(false), ''],
                    ['free', 'Freehand', () => start(true), ''],
                    ['undo', 'Undo vertex', () => {
                            s.vertices.pop();
                            updateSketch();
                        }, ''],
                    ['finish', 'Finish', () => end(true), ''],
                    ['cancel', 'Cancel', () => end(false), ''],
                    ['clear', 'Clear section', () => {
                            end(false);
                            s.clearFocus();
                            replacePath([]);
                            s.mode = 'select';
                            replaceGeneral([]);
                            updateTools();
                        }, 'map-action']
                ]) {
                    const b = L.DomUtil.create('button', cls, box);
                    b.type = 'button';
                    b.textContent = name;
                    s.buttons[key] = b;
                    L.DomEvent.on(b, 'click', fn);
                }
                s.msg = L.DomUtil.create('div', 'draw-msg', box);
                updateTools();
                map.on('click', e => {
                    if (s.drawing && !s.free)
                        add(e.latlng);
                });
                map.on('mousedown', e => {
                    if (s.drawing && s.free) {
                        s.dragging = true;
                        add(e.latlng);
                        s.last = e.containerPoint;
                    }
                });
                map.on('mousemove', e => {
                    s.coord.textContent = `${e.latlng.lng.toFixed(6)}°, ${e.latlng.lat.toFixed(6)}°`;
                    if (s.dragging && e.containerPoint.distanceTo(s.last) > 9) {
                        add(e.latlng);
                        s.last = e.containerPoint;
                    }
                });
                map.on('mouseup', e => {
                    if (s.dragging) {
                        add(e.latlng);
                        s.dragging = false;
                    }
                });
                document.addEventListener('mouseup', () => {
                    s.dragging = false;
                });
                s.updateLegend = () => {
                    const el = document.getElementById('raster-legend');
                    if (!el)
                        return;
                    el.replaceChildren();
                    for (const o of Object.values(s.overlays)) {
                        if (!map.hasLayer(o.layer))
                            continue;
                        const r = o.meta;
                        const item = document.createElement('div');
                        item.className = 'raster-key';
                        const label = document.createElement('strong');
                        label.textContent = r.label + (r.units ? ' (' + r.units + ')' : '');
                        item.append(label);
                        if (r.kind === 'categorical') {
                            const wrap = document.createElement('div');
                            wrap.style.display = 'grid';
                            wrap.style.gridTemplateColumns = 'repeat(auto-fit,minmax(170px,1fr))';
                            wrap.style.gap = '6px 12px';
                            for (const entry of (r.legend || [])) {
                                const row = document.createElement('div');
                                row.style.display = 'flex';
                                row.style.alignItems = 'center';
                                row.style.gap = '6px';
                                const sw = document.createElement('span');
                                sw.style.display = 'inline-block';
                                sw.style.width = '14px';
                                sw.style.height = '14px';
                                sw.style.border = '1px solid #666';
                                sw.style.background = entry.color;
                                const txt = document.createElement('span');
                                txt.textContent = entry.label;
                                row.append(sw, txt);
                                wrap.append(row);
                            }
                            item.append(wrap);
                            const note = document.createElement('small');
                            note.textContent = 'Colors are taken from the provided ArcGIS layer file.';
                            item.append(note);
                        } else {
                            const ramp = document.createElement('div');
                            ramp.className = 'raster-ramp';
                            ramp.style.background = 'linear-gradient(to right,' + r.colors.map(c => 'rgb(' + c.join(',') + ')').join(',') + ')';
                            const range = document.createElement('div');
                            range.className = 'raster-range';
                            for (const v of Array.from({ length: 5 }, (_, i) => r.range[0] + (r.range[1] - r.range[0]) * i / 4)) {
                                const t = document.createElement('span');
                                t.textContent = v.toFixed(1);
                                range.append(t);
                            }
                            item.append(ramp, range);
                            const note = document.createElement('small');
                            note.textContent = '2–98% display stretch · low/high end colors include clipped extremes · valid cells opaque.';
                            item.append(note);
                        }
                        el.append(item);
                    }
                };
                if (window._hvsrSelection)
                    s.syncSelection(window._hvsrSelection.ids, window._hvsrSelection.path);
                // Dispatch marker clicks according to the active drawing, selection or inspection mode.
                s.stationClick = (st, e) => {
                    if (s.drawing) {
                        if (!s.free)
                            add(L.latLng(st.lat, st.lon));
                    }
                    else if (s.mode === 'select' && !hasPath()) {
                        const ids = s.general.includes(st.id) ? s.general.filter(i => i !== st.id) : [...s.general, st.id];
                        replaceGeneral(ids);
                    }
                    else {
                        hvsrOpenWorkspace(document.getElementById('spectrum'));
                        // Use an incrementing event ID so repeat inspection of the same point works.
                        s.inspectSerial = (s.inspectSerial || 0) + 1;
                        set('map-click', {id: st.id, t: Date.now(), serial: s.inspectSerial});
                    }
                };
            }
            // Refresh map data and replace station/corridor layers for this payload.
            s.aoi = payload.aoi || [];
            s.aoiGroup.clearLayers();
            if (s.aoi.length >= 3) L.polygon(s.aoi.map(p => [p[1], p[0]]), {
                color: '#257d91', weight: 2, dashArray: '5 4', fillOpacity: .035, interactive: false
            }).addTo(s.aoiGroup);
            // Rebuild only when the borehole subset changes, not on every peak edit.
            const holes = payload.boreholes || [];
            const bhSignature = JSON.stringify(holes);
            if (s.boreholeSignature !== bhSignature) {
                s.boreholeGroup.clearLayers();
                for (const bh of holes) {
                    const wellogic = bh.source === 'Wellogic';
                    const m = new s.BoreholeSymbol([bh.lat, bh.lon], {
                        renderer:s.boreholeRenderer, pane:'boreholePane', radius:wellogic ? 4.5 : 4,
                        sourceShape:wellogic ? 'cross' : 'square',
                        color:wellogic ? '#075653' : '#624224',
                        fillColor:wellogic ? '#16b6ac' : '#d6a364', fillOpacity:.9, weight:1,
                        bubblingMouseEvents:true
                    });
                    const tip = document.createElement('span');
                    tip.textContent = bh.source + ' borehole: ' + bh.id;
                    m.bindTooltip(tip).addTo(s.boreholeGroup);
                }
                s.boreholeSignature = bhSignature;
            }
            s.points = payload.stations || [];
            s.allIds = payload.all_ids || [];
            s.lastPayload = payload;
            s.receiveCorridor(payload);
            s.group.clearLayers();
            s.markers.clear();
            for (const st of s.points) {
                const m = st.well ? L.marker([st.lat, st.lon], {
                    icon: s.wellIcon(st, false),
                    bubblingMouseEvents: false,
                    zIndexOffset: 100
                }) : L.circleMarker([st.lat, st.lon], {
                    radius: 5,
                    color: '#fff',
                    weight: 1,
                    fillColor: st.loaded ? '#157b9e' : '#84939f',
                    fillOpacity: .98,
                    bubblingMouseEvents: false
                });
                m.bindTooltip('');
                m.on('click', e => s.stationClick(st, e));
                m.addTo(s.group);
                s.markers.set(st.id, {
                    st,
                    m
                });
            }
            s.refreshSelection();
            s.renderSection();
            const areaKey = JSON.stringify(s.aoi);
            if (s.areaRevision !== areaKey && s.aoi.length >= 3) {
                const bounds = s.aoi.map(p => [p[1], p[0]]);
                if (el.clientWidth > 0) s.map.fitBounds(bounds, {padding: [25, 25]});
                else s.pendingAreaFit = bounds;
            }
            if (s.areaRevision !== areaKey) s.clearFocus();
            if (s.aoi.length < 3) s.pendingAreaFit = null;
            s.areaRevision = areaKey;
            s.rev = payload.revision;
            // The drawing functions are scoped to initialization, so expose the refresh hook.
            if (s.updateTools) s.updateTools();
            const layers = payload.rasters || {};
            for (const [key, old] of Object.entries(s.overlays)) {
                if (!layers[key] || layers[key].url !== old.url) {
                    s.map.removeLayer(old.layer);
                    delete s.overlays[key];
                }
            }
            for (const [key, r] of Object.entries(layers)) {
                if (!s.overlays[key]) {
                    const layer = L.imageOverlay(r.url, r.bounds, {
                        opacity: 1,
                        interactive: false,
                        pane: 'rasterPane'
                    });
                    s.overlays[key] = {
                        layer,
                        url: r.url,
                        meta: r
                    };
                }
            }
            // Layer controls outside the map. Only one opaque raster is visible at once.
            const toolbar = document.getElementById('map-layer-toolbar');
            // Keep only the chosen opaque raster visible and refresh its legend.
            function syncRaster() {
                for (const [key, o] of Object.entries(s.overlays)) {
                    if (key === s.activeRaster) {
                        if (!s.map.hasLayer(o.layer))
                            o.layer.addTo(s.map);
                    }
                    else if (s.map.hasLayer(o.layer))
                        s.map.removeLayer(o.layer);
                }
                s.updateLegend();
            }
            if (toolbar) {
                const prefs = payload.preferences || {};
                if (prefs.base && s.basemaps[prefs.base] && prefs.base !== s.activeBase) {
                    s.map.removeLayer(s.basemaps[s.activeBase]);
                    s.activeBase = prefs.base;
                    s.basemaps[s.activeBase].addTo(s.map);
                }
                if (prefs.raster === 'none' || s.overlays[prefs.raster])
                    s.activeRaster = prefs.raster;
                if (!s.overlays[s.activeRaster])
                    s.activeRaster = 'none';
                toolbar.replaceChildren();
                const makeSelect = (title, entries, value, change) => {
                    const label = document.createElement('label');
                    label.textContent = title;
                    const sel = document.createElement('select');
                    for (const [key, name] of entries) {
                        const o = document.createElement('option');
                        o.value = key;
                        o.textContent = name;
                        sel.append(o);
                    }
                    sel.value = value;
                    sel.addEventListener('change', () => change(sel.value));
                    label.append(sel);
                    toolbar.append(label);
                };
                makeSelect('Basemap', Object.keys(s.basemaps).map(k => [k, k]), s.activeBase, key => {
                    s.map.removeLayer(s.basemaps[s.activeBase]);
                    s.activeBase = key;
                    s.basemaps[key].addTo(s.map);
                    window.dash_clientside.set_props('map-preferences', {
                        data: {
                            base: s.activeBase,
                            raster: s.activeRaster
                        }
                    });
                });
                makeSelect('Map layer', [['none', 'None'], ...Object.entries(s.overlays).map(([k, o]) => [k, o.meta.label])], s.activeRaster, key => {
                    s.activeRaster = key;
                    syncRaster();
                    window.dash_clientside.set_props('map-preferences', {
                        data: {
                            base: s.activeBase,
                            raster: s.activeRaster
                        }
                    });
                });
            }
            syncRaster();
            s.group.eachLayer(m => {
                if (typeof m.bringToFront === 'function')
                    m.bringToFront();
            });
            if (el.clientWidth > 0) s.map.invalidateSize();
            return '';
        },
        // Independent focus layer survives ordinary map payload refreshes.
        focusPoint: function (target) {
            if (!target) return window.dash_clientside.no_update;
            const el = document.getElementById('leaflet-map');
            const s = el?._hvsr;
            if (!s) return 'Map not ready.';
            hvsrOpenWorkspace(el);
            s.map.invalidateSize({pan:false});
            s.pendingAreaFit = null;
            s.clearFocus();
            const ll = [target.lat, target.lon];
            // L.divIcon is a small DOM element, not a full-size interactive canvas.
            // Use textContent for labels; never interpolate a borehole ID into HTML.
            const content = document.createElement('div');
            const ring = document.createElement('div'); ring.className = 'hvsr-focus-ring';
            const label = document.createElement('span'); label.className = 'hvsr-focus-label';
            label.textContent = target.label;
            content.append(ring, label);
            s.focusMarker = L.marker(ll, {
                icon: L.divIcon({className:'hvsr-focus-icon', html:content,
                    iconSize:[28,28], iconAnchor:[14,14]}),
                interactive:false, keyboard:false, bubblingMouseEvents:false, pane:'hvsrFocusPane'
            }).addTo(s.map);
            s.updateTools();
            s.map.setView(ll, Math.max(s.map.getZoom(), 14));
            el.scrollIntoView({behavior:'smooth', block:'center'});
            return 'Located ' + target.label + ' · peak picks unchanged.';
        },
        syncSelection: function (ids, path) {
            window._hvsrSelection = {
                ids,
                path
            };
            const s = document.getElementById('leaflet-map')?._hvsr;
            if (s)
                s.syncSelection(ids, path);
            return window.dash_clientside.no_update;
        }
    }
});
/* Pointer-based sortable table. No native HTML drag/drop or browser drop targets. */
(function () {
    let drag = null;
    const rows = () => Array.from(document.querySelectorAll('#station-order .order-row'));
    const clearMarks = () => rows().forEach(r => r.classList.remove('dragging', 'drop-before', 'drop-after'));
    // Send the reordered ID list to Dash; Python validates it before storing it.
    function commit(ids, focusId) {
        const bridge = window.dash_clientside?.set_props;
        if (typeof bridge !== 'function') {
            document.getElementById('mapstatus').textContent = 'Reordering requires Dash 2.18 or newer.';
            return;
        }
        bridge('order-event', {
            data: {
                ids,
                t: Date.now()
            }
        });
        if (focusId)
            setTimeout(() => rows().find(r => r.dataset.station === focusId)?.querySelector('.drag-handle')?.focus(), 250);
    }
    document.addEventListener('pointerdown', e => {
        const handle = e.target.closest?.('#station-order .drag-handle');
        if (!handle || e.button !== 0)
            return;
        const row = handle.closest('.order-row');
        e.preventDefault();
        handle.setPointerCapture(e.pointerId);
        drag = {
            id: row.dataset.station,
            handle,
            pointer: e.pointerId,
            target: null
        };
        row.classList.add('dragging');
    });
    document.addEventListener('pointermove', e => {
        if (!drag || e.pointerId !== drag.pointer)
            return;
        const list = rows();
        if (!list.length)
            return;
        const container = document.getElementById('station-order'), rect = container.getBoundingClientRect();
        if (e.clientX < rect.left - 30 || e.clientX > rect.right + 30) {
            drag.target = null;
            return;
        }
        if (e.clientY < rect.top + 24)
            container.scrollTop -= 12;
        else if (e.clientY > rect.bottom - 24)
            container.scrollTop += 12;
        list.forEach(r => r.classList.remove('drop-before', 'drop-after'));
        const target = list.reduce((best, r) => {
            const b = r.getBoundingClientRect(), d = Math.abs(e.clientY - (b.top + b.height / 2));
            return !best || d < best.d ? {
                r,
                d,
                b
            } : best;
        }, null);
        const after = e.clientY > target.b.top + target.b.height / 2;
        drag.target = {
            id: target.r.dataset.station,
            after
        };
        target.r.classList.add(after ? 'drop-after' : 'drop-before');
    });
    document.addEventListener('pointerup', e => {
        if (!drag || e.pointerId !== drag.pointer)
            return;
        const { id, target } = drag;
        drag = null;
        clearMarks();
        if (!target || id === target.id)
            return;
        const ids = rows().map(r => r.dataset.station).filter(v => v !== id), n = ids.indexOf(target.id);
        if (n >= 0) {
            ids.splice(n + (target.after ? 1 : 0), 0, id);
            commit(ids, id);
        }
    });
    document.addEventListener('pointercancel', () => {
        drag = null;
        clearMarks();
    });
    document.addEventListener('keydown', e => {
        const h = e.target.closest?.('#station-order .drag-handle');
        if (!h || !['ArrowUp', 'ArrowDown'].includes(e.key))
            return;
        e.preventDefault();
        const id = h.closest('.order-row').dataset.station, ids = rows().map(r => r.dataset.station), i = ids.indexOf(id), j = i + (e.key === 'ArrowUp' ? -1 : 1);
        if (j >= 0 && j < ids.length) {
            [ids[i], ids[j]] = [ids[j], ids[i]];
            commit(ids, id);
        }
    });
    document.addEventListener('click', e => {
        if (e.target.closest?.('#inspectwell')) {
            hvsrOpenWorkspace(document.getElementById('spectrum'));
            setTimeout(() => document.getElementById('spectrum')?.scrollIntoView({
                behavior: 'smooth', block: 'center'
            }), 150);
        }
    });
})();
        </script>
        {%renderer%}
    </footer>
</body>
</html>"""
# Shared local server state: imported datasets, raster previews and caches. Dash stores separately hold interactive project values.
state = {
    'db': None,
    'boreholes': None,
    'aoi_cache': None,
    'curves': {},
    'rasters': {},
    'previews': {},
    'rastermeta': {},
    'geology': {},
    'geologymeta': {},
    'overlaymeta': {},
    'factor': 1,
    'profile_cache': None,
    'selection_cache': None,
    'original': None,
    'import_report': {}
}

def refresh_overlay_state():
    # Merge numeric raster previews and categorical geology previews for the map.
    state['overlaymeta'] = {**state.get('rastermeta', {}), **state.get('geologymeta', {})}

# ============================================================================
# REUSABLE UI COMPONENTS
# ============================================================================
# Reusable labeled input wrapper; keeps layout styling consistent.
def field(label, c):
    return html.Div([html.Label(label), c], className='field')

# Build a debounced numeric input. Calibration coefficients start read-only until custom mode is
# enabled.
def num(id, v, step=0.1, min=None, max=None):
    return dcc.Input(
        id=id,
        type='number',
        value=v,
        step=step,
        min=min,
        max=max,
        debounce=True,
        disabled=id in ('a', 'b')
    )

# Use mouseup updates to avoid replotting continuously during slider movement.
def slider(id, v, lo, hi, step, disabled=False):
    return dcc.Slider(
        id=id,
        value=v,
        min=lo,
        max=hi,
        step=step,
        marks=None,
        disabled=disabled,
        tooltip={'placement': 'bottom', 'always_visible': False},
        updatemode='mouseup'
    )

# Debounce source-path edits until the user finishes typing.
def text(id, v=''):
    return dcc.Input(id=id, type='text', value=v, debounce=True)

# The corridor control uses feet, while geometry and saved projects retain the
# original kilometre convention. Convert once when committing the numeric input.
KM_PER_FOOT = 0.0003048
CORRIDOR_MIN_FT = 1
CORRIDOR_MAX_FT = 100000
CORRIDOR_DEFAULT_FT = 6562  # Approximately the previous 2 km default.


def valid_corridor_km(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value)
            and CORRIDOR_MIN_FT * KM_PER_FOOT <= value <= CORRIDOR_MAX_FT * KM_PER_FOOT)


def parse_corridor_width(value):
    """Convert the numeric half-width in feet to kilometres without rounding."""
    if (not isinstance(value, (int, float)) or isinstance(value, bool)
            or not math.isfinite(value) or not CORRIDOR_MIN_FT <= value <= CORRIDOR_MAX_FT):
        raise ValueError('Enter a corridor half-width from 1 to 100,000 ft.')
    return value * KM_PER_FOOT


def corridor_input_feet(km):
    """Convert a saved kilometre width to feet, guarding floating-point endpoints."""
    return min(CORRIDOR_MAX_FT, max(CORRIDOR_MIN_FT, km / KM_PER_FOOT))


def corridor_width_text(km):
    return f'{km / KM_PER_FOOT:,.10g} ft each side'


@app.callback(
    Output('corridor', 'data'),
    Output('corridor-width-status', 'children'),
    Input('corridor-width', 'value'),
    State('corridor', 'data')
)
def apply_corridor_width(value, previous):
    """Invalid edits never replace the last committed geometry or selection."""
    try:
        km = parse_corridor_width(value)
    except ValueError as error:
        status = str(error)
        if valid_corridor_km(previous):
            status += ' Keeping previous corridor: ' + corridor_width_text(previous) + '.'
        return no_update, status
    status = 'Applied half-width: ' + corridor_width_text(km) + '.'
    # Restoring the input may introduce a negligible text round-trip difference.
    # Keep the saved full precision when the values are effectively identical.
    if valid_corridor_km(previous) and math.isclose(km, previous, rel_tol=1e-15, abs_tol=0):
        return no_update, status
    return km, status


# Common Plotly graph configuration used throughout the workspace.
def graph(id):
    return dcc.Graph(id=id, config={'displaylogo': False, 'scrollZoom': True, 'responsive': True})

# Build Dash tables with shared styling; callers can override pagination, sorting and other
# options.
def table(id, **kw):
    defaults = dict(
        page_size=12,
        style_table={'overflowX': 'auto'},
        style_cell={
            'textAlign': 'left',
            'padding': '4px 6px',
            'fontSize': 11,
            'whiteSpace': 'normal',
            'height': 'auto',
            'minWidth': '65px',
            'maxWidth': '165px'
        }
    )
    return dash_table.DataTable(id=id, **{**defaults, **kw})

# Convert (display label, stored value) pairs to Dash dropdown options.
def options(pairs):
    return [{'label': l, 'value': v} for l, v in pairs]

# Wrap each workspace in a consistently styled container.
def panel(title, children):
    # Native disclosure keeps all Dash inputs mounted and preserves their values.
    # Main workspaces start expanded; closing a workspace only hides its contents.
    return html.Details([
        html.Summary(title, className='workspace-title'),
        html.Div(children, className='workspace-content')
    ], className='panel workspace-panel', open=True)


def control_group(title, children, opened=False, class_name='section-control-group'):
    """Independent disclosure for display options; never recreate input IDs."""
    return html.Details([html.Summary(title), *children], open=opened, className=class_name)


def default_workbook(stem, preferred='.xlsx'):
    """Discover either Excel format at the standard local path; explicit paths still win."""
    folder = ROOT / 'data'
    alternate = '.xls' if preferred == '.xlsx' else '.xlsx'
    for suffix in (preferred, alternate):
        path = folder / (stem + suffix)
        if path.is_file():
            return str(path)
    return str(folder / (stem + preferred))
# Declare the workspace and all component IDs referenced by callbacks below.
# Individual display layers; legacy project 'refs' is expanded on restore.
SECTION_LAYER_OPTIONS = [
    ('Normal H/V traces', 'normal'),
    ('Active calibration H/V traces', 'active'),
    ('Inactive calibration H/V traces', 'inactive'),
    ('Station baselines', 'baselines'),
    ('DEM / ground surface', 'dem'),
    ('Draft bedrock / drift reference', 'draft'),
    ('Reported well depth', 'well'),
    ('Interpreted bedrock', 'horizon'),
    ('Database peak markers', 'database-peaks'),
    ('Interpreted peak markers', 'interpreted-peaks'),
    ('Detected peak markers', 'candidates'),
    ('Peak-to-station guides', 'ties'),
    ('Station ID labels', 'labels'),
    ('Hide Poor / Redo / Bad', 'hide'),
    ('Cross-section legend', 'legend'),
]
SECTION_LAYER_DEFAULTS = [k for _, k in SECTION_LAYER_OPTIONS if k not in ('candidates', 'labels', 'hide')]


BOREHOLE_SOURCE_FLAGS = [('Show MGS boreholes', 'mgs'), ('Show Wellogic boreholes', 'wellogic')]
BOREHOLE_SOURCE_DEFAULTS = ['mgs', 'wellogic']


def visible_borehole_sources(flags):
    """Visibility only; never remove data or alter the calibration fit."""
    flags = set(flags or [])
    return tuple(source for source, flag in [('MGS', 'mgs'), ('Wellogic', 'wellogic')] if flag in flags)


def migrate_borehole_flags(project):
    """Translate legacy master switches; preserve explicitly hidden sources in new saves."""
    project.setdefault('bh-flags', ['show', 'legend', 'paired'])
    project.setdefault('bh-map-flags', ['map'])
    for field, legacy in [('bh-flags', 'show'), ('bh-map-flags', 'map')]:
        values = project[field]
        if not isinstance(values, list):
            continue  # Existing project validator reports the invalid type.
        if legacy in values:
            project[field] = list(dict.fromkeys([v for v in values if v != legacy] + BOREHOLE_SOURCE_DEFAULTS))
    return project


def expanded_layers(flags):
    """Convert old all-reference toggle without re-enabling layers in new projects."""
    layers = set(flags or [])
    if 'refs' in layers:
        layers.remove('refs')
        layers.update(('dem', 'draft', 'well', 'normal', 'active', 'inactive', 'baselines',
                       'database-peaks', 'interpreted-peaks', 'ties', 'legend'))
    return layers


app.layout = html.Div(
    [
        # Application title and version.
        html.H1('MGS HVSR Plotter'),
        html.P('v0.34 • Geographic cross sections, geology overlays, and exploratory calibration'),
        html.Div(
            [
                # Project snapshots are JSON; source files remain on disk.
                html.Button('Save project', id='save-project', n_clicks=0),
                dcc.Upload(
                    id='load-project',
                    children=html.Button('Load project'),
                    accept='.json',
                    multiple=False
                ),
                html.Span(id='project-status', className='muted')
            ],
            className='project-bar'
        ),
        dcc.Download(id='project-download'),
        html.Details(
            [
                # Workbook and ASCII input settings.
                html.Summary('Data sources — workbook and Grilla spectra'),
                html.Div(
                    [
                        field(
                            'HVSR database workbook (.xls or .xlsx)',
                            text('dbpath', default_workbook('HVSR_pts'))
                        ),
                        field(
                            'Grilla ASCII folder (recursive)',
                            text('ascpath', str(ROOT / 'data/ascii'))
                        ),
                        html.Button('Load / refresh data', id='refresh', n_clicks=0)
                    ],
                    className='paths'
                )
            ],
            className='settings',
            open=False
        ),
        html.Div(id='status'),
        html.Details([html.Summary('Import QA issues'), html.Pre(id='issues')]),
        *[
            # Client-side state stores carry revision counters, picks, selections and fit results.
            dcc.Store(id=k, data=v) for k, v in [
                ('revision', 0),
                ('path', []),
                ('corridor', CORRIDOR_DEFAULT_FT * KM_PER_FOOT),
                ('aoi', []),
                ('bhrev', 0),
                ('map-click', None),
                ('map-focus', None),
                ('map-selection-sync', None),
                ('map-payload', None),
                ('rasterrev', 0),
                ('georev', 0),
                ('picks', {}),
                ('approvals', {}),
                ('fit-result', None),
                ('order-event', None),
                ('map-preferences', {})
            ]
        ],
        dcc.Download(id='download'),
        html.Details(
            [
                # Optional raster paths, source vertical units and load controls.
                html.Summary('Raster sources — DEM / bedrock / drift thickness'),
                html.P(
                    'Enter local GeoTIFF paths. Defaults point to the Montcalm rasters in data/rasters. Rasters must share a vertical datum; select their value units. Select one opaque raster at a time above the map; its legend appears below the map.'
                ),
                html.Div(
                    [
                        field(
                            'Ground surface DEM',
                            text('surface', str(ROOT / 'data/rasters/Montcalm_DEM_ft_10m.tif'))
                        ),
                        field(
                            'Draft bedrock elevation',
                            text('bedrock', str(ROOT / 'data/rasters/Montcalm_BT_V1_EBK.tif'))
                        ),
                        field(
                            'Drift thickness',
                            text('drift', str(ROOT / 'data/rasters/Montcalm_DT_V1_EBK.tif'))
                        ),
                        field(
                            'Raster value units',
                            dcc.Dropdown(
                                id='units',
                                options=options([('Feet', 'ft'), ('Meters', 'm')]),
                                value='ft',
                                clearable=False
                            )
                        ),
                        html.Button('Load rasters', id='loadrasters', n_clicks=0)
                    ],
                    className='paths'
                )
            ],
            className='settings',
            open=False
        ),
        html.Div(id='rasterstatus'),
        html.Details(
            [
                html.Summary('Geology polygon sources — surficial and bedrock map units'),
                html.P('Load a surficial geology shapefile plus .lyrx symbology, and a bedrock geology shapefile plus .lyrx symbology. These are displayed on the map as selectable overlays and are sampled to color the DEM / bedrock surfaces in cross section. Unknown areas plot dark gray.'),
                html.Div(
                    [
                        field('Surficial geology shapefile (.shp or zipped shapefile path)', text('sg-shape', str(ROOT / 'Montcalm_SG_shapefile.zip'))),
                        field('Surficial geology symbology (.lyrx)', text('sg-lyrx', str(ROOT / 'Montcalm_SG_Symbo.lyrx'))),
                        field('Bedrock geology shapefile (.shp or zipped shapefile path)', text('bg-shape', str(ROOT / 'Montcalm_BG_shapefile.zip'))),
                        field('Bedrock geology symbology (.lyrx)', text('bg-lyrx', str(ROOT / 'Montcalm_BG_Symbo.lyrx'))),
                        html.Button('Load geology', id='loadgeology', n_clicks=0)
                    ],
                    className='paths'
                )
            ],
            className='settings',
            open=False
        ),
        html.Div(id='geologystatus'),
        html.Details([
            html.Summary('Borehole sources — locations and aggregated lithology'),
            html.P('Use complete Excel exports (.xls or .xlsx) for either or both databases. Wellogic requires its existing aggregate lithology column. Clear both paths to disable a source. Only linked valid intervals inside the AOI and corridor are plotted; source files are read-only.'),
            html.Div([
                field('MGS borehole locations (.xls or .xlsx)', text('bh-loc-path', default_workbook('BH_Loc', '.xls'))),
                field('MGS borehole lithology (.xls or .xlsx)', text('bh-lith-path', default_workbook('BH_Lith', '.xls'))),
                field('Wellogic locations (.xls or .xlsx)', text('well-loc-path', default_workbook('Wellogic_Loc'))),
                field('Wellogic lithology (.xls or .xlsx)', text('well-lith-path', default_workbook('Wellogic_Lith'))),
                html.Button('Load / refresh boreholes', id='load-boreholes', n_clicks=0),
                html.Button('Download join QA', id='download-bh-qa', n_clicks=0),
                dcc.Download(id='bh-qa-download')
            ], className='paths'),
            html.Div(id='bhstatus', className='muted')
        ], className='settings', open=False),
        html.Div(
            [
                panel(
                    # Geographic selection, manual ordering and station inspection workspace.
                    'Map and transect',
                    [
                        control_group('Map & transect options', [
                            html.Div([field('Corridor half-width (ft, each side)',
                                            num('corridor-width', CORRIDOR_DEFAULT_FT, step='any',
                                                min=CORRIDOR_MIN_FT, max=CORRIDOR_MAX_FT))], className='controls'),
                            html.Div(id='corridor-width-status', className='muted'),
                            dcc.Checklist(id='bh-map-flags', options=options(BOREHOLE_SOURCE_FLAGS),
                                          value=BOREHOLE_SOURCE_DEFAULTS.copy(), inline=True)
                        ], opened=True),
                        html.Div('Draw a mapping area (AOI) polygon, then draw a transect or select stations. No map or section points are shown until an AOI is defined.', className='workflow'),
                        html.Div(id='draw-toolbar'),
                        control_group('Basemap & raster display', [
                            html.Div(id='map-layer-toolbar', className='map-layer-toolbar')
                        ], opened=True),
                        html.Div('Loading map…', id='leaflet-map'),
                        html.Div(id='raster-legend'),
                        html.Div(
                            [
                                html.Span([html.B('▲ ', style={'color': '#22944c'}), 'Live calibration']),
                                html.Span([html.B('◆ ', style={'color': '#5d2683'}), 'Calibration not used']),
                                html.Span([html.B('● ', style={'color': '#157b9e'}), 'HVSR (gray = no spectrum)']),
                                html.Span([html.B('■ ', style={'color': '#b17b3f'}), 'MGS borehole']),
                                html.Span([html.B('✚ ', style={'color': '#087e79'}), 'Wellogic borehole']),
                                html.Span([html.Span(className='selected-key'), 'In cross section'])
                            ],
                            className='map-key'
                        ),
                        html.Div(id='map-error', className='muted'),
                        html.Div(id='map-focus-status', className='muted'),
                        html.Div(id='mapstatus', className='muted'),
                        html.Details(
                            [
                                html.Summary('General transect — select / reorder stations'),
                                field(
                                    'Add or remove stations',
                                    dcc.Dropdown(id='general', multi=True, value=[])
                                ),
                                field(
                                    'Station order (no drawn transect)',
                                    dcc.Dropdown(
                                        id='order-mode',
                                        options=options(
                                            [
                                                (
                                                    'Alphabetical — county / township / Field ID',
                                                    'alphabetical'
                                                ),
                                                ('Custom — selection / manual order', 'custom')
                                            ]
                                        ),
                                        value='alphabetical',
                                        clearable=False
                                    )
                                ),
                                html.P(
                                    'Click map stations in Select points mode or use this list. For a drawn transect, first use “Use corridor stations as manual”. Alphabetical by default; drag handles (or press ↑/↓) to switch to custom order. Used when no section line is drawn.',
                                    className='muted'
                                ),
                                html.Div(id='station-order', className='station-order')
                            ],
                            open=False,
                            id='general-details'
                        )
                    ]
                ),
                panel(
                    'Station spectrum',
                    [
                        field('Inspect station', dcc.Dropdown(id='station')),
                        html.Button('Show on map', id='spectrum-locate', n_clicks=0),
                        control_group('Spectrum display options', [dcc.Checklist(
                            id='spectrum-flags',
                            options=options(
                                [
                                    (' Show detected peak markers', 'detected'),
                                    (' Show depth-derived frequency guides', 'guides')
                                ]
                            ),
                            value=['guides'],
                            inline=True
                        )]),
                        graph('spectrum'),
                        html.Div(id='pickstatus', className='workflow'),
                        html.Div(id='peak-bubbles'),
                        html.P(
                            'Select a frequency or click the measured H/V curve. Depth guides are not measured peaks.',
                            className='muted'
                        )
                    ]
                )
            ],
            className='two'
        ),
        panel(
            # Equation coefficients, vertical axis, amplitude scaling and reference controls.
            'Cross section',
            [
                # One master disclosure hides all options without hiding the graph.
                control_group('Cross-section options', [
                    # Keep calibration, axis, and trace styling in separate readable groups.
                    html.Div([
                        control_group('Calibration equation', [
                            html.Div([
                                dcc.Checklist(id='custom-equation',
                                    options=options([(' Custom Equation', 'custom')]),
                                    value=[], inline=True),
                                field('Coefficient a (ft at 1 Hz)', html.Div([
                                    num('a', 488.28917, 0.01, 1),
                                    slider('a-slider', 488.28917, 1, 2000, 0.01, True)
                                ])),
                                field('Exponent b', html.Div([
                                    num('b', -1, 0.01, -4, -0.001),
                                    slider('b-slider', -1, -4, -0.001, 0.001, True)
                                ]))
                            ], className='section-control-grid calibration-controls')
                        ]),
                        control_group('Axes & spacing', [
                            html.Div([
                                field('Horizontal spacing', dcc.Dropdown(
                                    id='spacing', options=options([('Equal station spacing', 'equal')]),
                                    value='equal', clearable=False)),
                                field('Distance units', dcc.Dropdown(
                                    id='distance-units', options=options([('Miles', 'mi'), ('Feet', 'ft')]),
                                    value='mi', clearable=False, disabled=True)),
                                field('Vertical axis', dcc.Dropdown(
                                    id='mode', options=options([
                                        ('Calculated elevation (ft)', 'elevation'),
                                        ('Calculated depth (ft)', 'depth'), ('Frequency (Hz)', 'frequency')
                                    ]), value='elevation', clearable=False)),
                                field('Y min (Auto if blank)', dcc.Input(
                                    id='y-min', type='number', placeholder='Auto', value=None,
                                    debounce=True, step='any')),
                                field('Y max (Auto if blank)', dcc.Input(
                                    id='y-max', type='number', placeholder='Auto', value=None,
                                    debounce=True, step='any'))
                            ], className='section-control-grid axis-controls'),
                            html.Small('Y limits use the selected vertical units; leave blank for Auto.', className='muted')
                        ]),
                        control_group('Trace & reference styling', [
                            html.Div([
                                field('Trace alignment', dcc.Dropdown(
                                    id='alignment', options=options([
                                        ('Selected peak-centered', 'peak'), ('Station-centered', 'station')
                                    ]), value='peak', clearable=False)),
                                field('Amplitude scale (×)', html.Div([
                                    num('width', 0.25, 0.05, 0.01, 3),
                                    slider('width-slider', 0.25, 0.01, 3, 0.01)
                                ])),
                                field('Reference bar width (×)', html.Div([
                                    num('bar-width', 0.3, 0.05, 0.05, 2),
                                    slider('bar-width-slider', 0.3, 0.05, 2, 0.01)
                                ]))
                            ], className='section-control-grid')
                        ])
                    ], className='section-control-groups'),
                    html.Details([
                        html.Summary('Cross-section layers & labels'),
                        html.Div([
                            html.Div([
                                dcc.Checklist(id='flags', options=options(SECTION_LAYER_OPTIONS), value=SECTION_LAYER_DEFAULTS)
                            ]),
                            html.Div([
                                html.Strong('Borehole lithology'),
                                dcc.Checklist(id='bh-flags', options=options(BOREHOLE_SOURCE_FLAGS + [
                                    ('Calibration wells only (drawn section)', 'calibration'),
                                    ('Calibration logs in equal spacing', 'paired'),
                                    ('Borehole ID labels', 'labels'),
                                    ('Lithology legend', 'legend')
                                ]), value=BOREHOLE_SOURCE_DEFAULTS + ['legend', 'paired']),
                                field('Borehole stick width (pixels)', num('bh-width', 9, 1, 2, 25))
                            ])
                        ], className='layer-columns'),
                        html.P('True distance: logs use actual projected locations. Equal spacing: linked calibration logs appear just left of their stations. Logs require elevation or depth mode. Visibility never changes selections, picks, calibration or export.', className='muted')
                    ], open=False, className='section-layers'),
                    control_group('Cross-section click action', [
                        dcc.RadioItems(id='section-action', options=options([
                            ('Select peak', 'pick'), ('Show on map', 'locate')
                        ]), value='pick', inline=True),
                        html.Span('Show on map locates a station or borehole without editing its peak.', className='muted'),
                        html.Div(id='section-locate-status', className='muted')
                    ], opened=True, class_name='section-control-group section-action-group'),
                ], opened=False, class_name='section-control-group section-options'),
                html.Div(id='equation', className='workflow'),
                html.Div(graph('section'), className='section-wrap'),
                html.Div(id='sectionstatus')
            ]
        ),
        panel(
            # Select well controls and inspect the live fit.
            'Calibration workspace',
            [
                html.P(
                    'Check wells to fit immediately. Uses interpreted peak, otherwise database peak. Custom Equation overrides the fit. Review default well selections before using results. Both axes are logarithmic; R² is evaluated in depth space for checked wells.'
                ),
                html.Div(id='approvalstatus'),
                html.Div(
                    [
                        html.Div(
                            [
                                html.P(
                                    'Click a column header sort arrow to change the display order. '
                                    'Sorting does not change which wells are checked.',
                                    className='muted'
                                ),
                                table(
                                    'welltable',
                                    row_selectable='multi',
                                    selected_rows=[],
                                    page_action='none',
                                    sort_action='native',
                                    sort_mode='single',
                                    sort_by=[],
                                    fixed_rows={'headers': True},
                                    style_table={'maxHeight': '480px', 'overflowY': 'auto', 'overflowX': 'auto'},
                                    style_header={'backgroundColor': '#f4f7f9', 'cursor': 'pointer'}
                                ),
                                html.Div(
                                    [
                                        html.Button(
                                            'Inspect selected row',
                                            id='inspectwell',
                                            n_clicks=0
                                        ),
                                        html.Span(
                                            'Select a well row, then Inspect.',
                                            className='muted'
                                        )
                                    ],
                                    className='controls'
                                )
                            ]
                        ),
                        html.Div([html.Div(id='fitstatus', className='workflow'), graph('fitplot')])
                    ],
                    className='calibration-body'
                ),
                html.P(
                    'Poor / Redo controls may be included explicitly for exploration. Bad data is excluded. Well elevation is approximate without actual well collar elevation. Draft raster values are not used for fitting.'
                )
            ]
        ),
        html.Details(
            [
                # Scrollable review table; Excel button exports every original record.
                html.Summary('Current cross-section review / Export full database'),
                html.Button('Export full database (Excel)', id='export', n_clicks=0),
                html.P(
                    'All original records and fields are preserved. New comparison fields use reference depth − calculated depth; percent uses calculated depth as denominator. Prior deviation fields retain their original convention. Bounds propagate reported frequency error only.',
                    className='muted'
                ),
                html.Div(id='review-status', className='muted'),
                html.P(
                    'Scroll to see all selected stations. Click a column header sort arrow to sort ascending or descending; sorting changes this review only.',
                    className='muted'
                ),
                table(
                    'picktable',
                    page_action='none',
                    sort_action='native',
                    sort_mode='single',
                    sort_by=[],
                    fixed_rows={'headers': True},
                    style_table={'height': '480px', 'overflowY': 'auto', 'overflowX': 'auto'},
                    style_header={'backgroundColor': '#f4f7f9', 'cursor': 'pointer'}
                )
            ],
            className='settings',
            open=False
        ),
        html.P(
            'Save a project JSON to preserve edits and settings; Excel exports include all source rows and new interpretation fields. Source data files are referenced, not embedded.'
        )
    ],
    className='shell'
)

# ============================================================================
# IMPORT AND STATION ORDERING
# ============================================================================
# Summarize file matching and duplicate/missing spectrum diagnostics after import.
def import_status(db, report):
    items = [
        ('Excel records', len(db)),
        ('ASCII files', report['files']),
        ('Matched stations', report['matched']),
        ('Matched-ID files', report['matched_files']),
        ('Duplicate-blocked stations', report['duplicate_stations']),
        ('Stations without usable matching file', report['unmatched_stations']),
        ('Unmatched / invalid files', report['unmatched_files']),
        ('Located', int(db.x.notna().sum())),
        ('Well controls', int((db.DEPTH2BDRK > 0).sum()))
    ]
    return html.Div(
        [html.Span([label + ': ', html.B(str(n))]) for label, n in items],
        className='import-counts'
    )

def field_id_key(i):
    """County, township, then the remaining Field ID segments (case-insensitive)."""
    return tuple(str(i).strip().upper().split('-'))

# Sort normalized station IDs by county, township and remaining segments.
def alphabetical_ids(ids):
    return sorted(ids or [], key=field_id_key)

def calibration_wells(db):
    """Return the canonical calibration table rows in county/township/Field ID order.

    Dash native sorting changes only the displayed order, not the source data or
    selected_rows indices. Use this same canonical order for selection, fitting,
    export and project restoration so a checkbox always identifies the same well.
    """
    wells = db[db.DEPTH2BDRK > 0]
    return wells.loc[alphabetical_ids(list(wells.index))]


def calibration_well_id(row):
    """Preserve mixed numeric and alphanumeric well identifiers as text."""
    value = row.get('NEAREST_WELL')
    if pd.isna(value):
        return None
    if isinstance(value, (float, np.floating)) and float(value).is_integer():
        return str(int(value))
    return str(value)


# Only default selections are sorted; custom order is preserved verbatim.
def section_ids(ids, order_mode):
    return list(ids or []) if order_mode == 'custom' else alphabetical_ids(ids)

# Always alphabetize the spectrum dropdown independently of the section order.
def station_options(db, curves):
    return options(
        [
            (i + (' • spectrum' if i in curves else ''), i) for i in alphabetical_ids(
                list(db.index)
            )
        ]
    )

def scoped_db(db, aoi):
    key = (id(db), tuple(tuple(v) for v in (aoi or [])))
    cached = state.get('aoi_cache')
    if cached is not None and cached[0] == key:
        return cached[1]
    try:
        subset = filter_stations(db, aoi)
    except (ValueError, TypeError):
        subset = db.iloc[:0].copy()
    subset.attrs.update(db.attrs)
    state['aoi_cache'] = (key, subset)
    return subset


@app.callback(
    Output('station', 'options'), Output('general', 'options'),
    Input('revision', 'data'), Input('aoi', 'data')
)
def scope_options(rev, aoi):
    db = state['db']
    opt = station_options(scoped_db(db, aoi), state['curves']) if db is not None else []
    return opt, opt


@app.callback(
    Output('bhrev', 'data'), Output('bhstatus', 'children'),
    Input('aoi', 'data'), Input('load-boreholes', 'n_clicks'),
    Input('bh-loc-path', 'value'), Input('bh-lith-path', 'value'),
    Input('well-loc-path', 'value'), Input('well-lith-path', 'value'),
    State('bhrev', 'data')
)
def refresh_boreholes(aoi, _, loc, lith, well_loc, well_lith, rev):
    # Only read the full Excel exports after a valid AOI exists. Cached by source signature.
    state['boreholes'] = None
    try:
        if polygon(aoi) is None:
            return (rev or 0) + 1, 'Draw a mapping area to load borehole logs.'
        bh, messages = load_borehole_sources(loc, lith, well_loc, well_lith)
        state['boreholes'] = bh
        source_status = ' | '.join(messages)
        if bh is None:
            return (rev or 0) + 1, source_status + ' HVSR remains available.'
        r = bh.report
        counts = bh.scope(aoi).source.value_counts()
        source_counts = ', '.join(f'{name}: {count:,}' for name, count in counts.items())
        return (rev or 0) + 1, (
            f"{source_status} | {len(bh.scope(aoi)):,} linked log locations in AOI ({source_counts or 'none'}); {r['linked_holes']:,} linked in source files; "
            f"{r['linked_intervals']:,} valid located intervals. "
            f"QA: {r['ambiguous_intervals']:,} ambiguous and {r['unmatched_intervals']:,} unmatched intervals excluded; "
            f"{r['unlocated_intervals']:,} unlocated; {r['invalid_depth_intervals']:,} invalid depth intervals excluded; "
            f"{r['unclassified_intervals']:,} blank aggregate classes; {r['overlapping_holes']:,} overlapping logs; "
            f"{r['missing_dem_holes']:,} linked logs missing DEM elevation (raster/log elevation fallback)."
        )
    except Exception as e:
        return (rev or 0) + 1, f'Borehole data not loaded: {e}. HVSR remains available.'


@app.callback(Output('bh-qa-download', 'data'), Input('download-bh-qa', 'n_clicks'), prevent_initial_call=True)
def download_bh_qa(_):
    bh = state.get('boreholes')
    if bh is None:
        return no_update
    columns = ['Source', 'Borehole ID', 'County', 'Reason', 'Intervals', 'Lithology OBJECTIDs', 'Candidate location OBJECTIDs']
    frame = pd.DataFrame(bh.join_issues, columns=columns)
    return dict(content=frame.to_csv(index=False), filename='BH_join_QA.csv', type='text/csv')


# Reuse spatial selection while database identity, geometry, corridor and station order are
# unchanged.
def cached_section(db, vertices, w, ordered, order_mode='alphabetical'):
    ordered = section_ids(ordered, order_mode)
    key = (id(db), tuple((tuple(p) for p in vertices or [])), float(w), tuple(ordered or []))
    old = state.get('selection_cache')
    if old is None or old[0] != key:
        state['selection_cache'] = (key, select_section(db, vertices, w, ordered))
    return state['selection_cache'][1]

# ============================================================================
# MAP, DATA LOADING AND SELECTION CALLBACKS
# ============================================================================
# True distance is available only for a valid drawn transect; general selections use equal
# spacing.
@app.callback(
    Output('spacing', 'options'),
    Output('spacing', 'value'),
    Output('distance-units', 'disabled'),
    Input('path', 'data'),
    State('spacing', 'value')
)
def spacing_options(vertices, current):
    drawn = bool(vertices and len(vertices) >= 2 and (len({tuple(v) for v in vertices}) >= 2))
    return (
        options(
            [('True distance', 'distance'), ('Equal station spacing', 'equal')] if drawn else [
                ('Equal station spacing', 'equal')
            ]
        ),
        current if drawn and current in ('distance', 'equal') else 'equal',
        not drawn
    )

# Serve in-memory raster previews rather than transmitting raster pixels through Dash stores.
@app.server.route('/raster-preview/<kind>/<version>.png')
def raster_image(kind, version):
    data = state['previews'].get(kind)
    return Response(data, mimetype='image/png', headers={'Cache-Control': 'no-store'}) if data else (
        'Not found',
        404
    )

# Read the Excel workbook and ASCII files; reset dependent caches and initialize selection
# controls.
@app.callback(
    Output('revision', 'data'),
    Output('status', 'children'),
    Output('issues', 'children'),
    Output('station', 'value'),
    Output('general', 'value'),
    Output('welltable', 'selected_rows'),
    Output('picks', 'data'),
    Output('order-mode', 'value'),
    Input('refresh', 'n_clicks'),
    State('dbpath', 'value'),
    State('ascpath', 'value'),
    State('revision', 'data'),
    State('aoi', 'data')
)
def refresh(_, dbpath, ascpath, rev, aoi):
    try:
        db, original = read_database(dbpath, return_original=True)
        if not Path(ascpath).is_dir():
            raise ValueError('ASCII folder not found')
        curves, issues, report = load_spectra(ascpath, db, return_report=True)
        state.update(
            db=db,
            original=original,
            curves=curves,
            profile_cache=None,
            selection_cache=None,
            aoi_cache=None,
            import_report=report
        )
        wells = calibration_wells(db)
        general = alphabetical_ids(list(scoped_db(db, aoi).index))
        loaded = [i for i in general if i in curves]
        selected = [n for n, (i, r) in enumerate(wells.iterrows()) if usable_well(i, r, curves, {})]
        return (
            rev + 1,
            import_status(db, report),
            '\n'.join(issues) or 'No import issues.',
            loaded[0] if loaded else (general[0] if general else None),
            general,
            selected,
            {},
            'alphabetical'
        )
    except Exception as e:
        return (no_update, f'Import failed: {e}', str(e), *[no_update] * 5)

# Load available raster previews independently, collecting failures without discarding successful
# layers.
@app.callback(
    Output('rasterrev', 'data'),
    Output('rasterstatus', 'children'),
    Input('loadrasters', 'n_clicks'),
    State('surface', 'value'),
    State('bedrock', 'value'),
    State('drift', 'value'),
    State('units', 'value'),
    State('rasterrev', 'data')
)
def load_rasters(_, s, b, d, units, rev):
    rasters = {}
    previews = {}
    meta = {}
    issues = []
    version = str(time.time_ns())
    for kind, p, label in [
        ('surface', s, 'Ground DEM'),
        ('bedrock', b, 'Draft bedrock elevation'),
        ('drift', d, 'Drift thickness')
    ]:
        if not p:
            continue
        try:
            png, bounds, vr = preview(p, kind)
            rasters[kind] = p
            previews[kind] = png
            meta[kind] = {
                'url': f'/raster-preview/{kind}/{version}.png',
                'bounds': bounds,
                'range': vr,
                'label': label,
                'units': units,
                'colors': COLORS[kind]
            }
        except Exception as e:
            issues.append(f'{kind}: {e}')
    merged_previews = {k: v for k, v in state.get('previews', {}).items() if k not in state.get('rastermeta', {})}
    merged_previews.update(previews)
    state.update(
        rasters=rasters,
        previews=merged_previews,
        rastermeta=meta,
        factor=3.280839895 if units == 'm' else 1,
        profile_cache=None
    )
    refresh_overlay_state()
    return (
        rev + 1,
        f'{len(rasters)} raster(s) loaded. ' + (
            ' | '.join(issues) if issues else 'Select a map layer above the map.' if rasters else 'No rasters loaded; station reference bars only.'
        )
    )

# Load surficial and bedrock geology polygon overlays and color metadata from shapefiles
# plus ArcGIS layer files. These are used both on the map and in lith-aware sections.
@app.callback(
    Output('georev', 'data'),
    Output('geologystatus', 'children'),
    Input('loadgeology', 'n_clicks'),
    State('sg-shape', 'value'),
    State('sg-lyrx', 'value'),
    State('bg-shape', 'value'),
    State('bg-lyrx', 'value'),
    State('georev', 'data')
)
def load_geology(_, sg_shape, sg_lyrx, bg_shape, bg_lyrx, rev):
    if state.get('db') is not None:
        local_crs = state['db'].attrs['local_crs']
    else:
        local_crs = 'EPSG:3857'
    geology = {}
    gmeta = {}
    gpreviews = {}
    issues = []
    version = str(time.time_ns())
    for key, shape_path, lyrx_path, label in [
        ('surficial', sg_shape, sg_lyrx, 'Surficial geology'),
        ('bedrock', bg_shape, bg_lyrx, 'Bedrock geology')
    ]:
        if not shape_path or not lyrx_path:
            continue
        try:
            layer = load_geology_layer(shape_path, lyrx_path, key, label, local_crs)
            png, bounds, vr = geology_preview_png(layer)
            geology[key] = layer
            preview_key = f'geo_{key}'
            gpreviews[preview_key] = png
            gmeta[preview_key] = {
                'url': f'/raster-preview/{preview_key}/{version}.png',
                'bounds': bounds,
                'range': vr,
                'label': label,
                'units': 'categorical',
                'kind': 'categorical',
                'legend': layer.legend
            }
        except Exception as e:
            issues.append(f'{label}: {e}')
    preserved = {k: v for k, v in state.get('previews', {}).items() if not str(k).startswith('geo_')}
    preserved.update(gpreviews)
    state.update(geology=geology, geologymeta=gmeta, previews=preserved, profile_cache=None)
    refresh_overlay_state()
    return (
        rev + 1,
        f'{len(geology)} geology layer(s) loaded. ' + (
            ' | '.join(issues) if issues else 'Select a map layer above the map.' if geology else 'No geology layers loaded.'
        )
    )


# Render the visible station order and accessible drag handles.
@app.callback(
    Output('station-order', 'children'),
    Input('general', 'value'),
    Input('order-mode', 'value')
)
def order_rows(ids, order_mode):
    return [
        html.Div(
            [
                html.Button(
                    '⠿',
                    className='drag-handle',
                    type='button',
                    title='Drag to reorder; arrow keys also move this station',
                    **{'aria-label': f'Move {i}'}
                ),
                html.Span(str(n + 1), className='order-num'),
                html.Span(i)
            ],
            className='order-row',
            **{'data-station': i}
        ) for n, i in enumerate(section_ids(ids, order_mode))
    ]

# Accept a reorder event only if it contains exactly the currently selected station IDs.
@app.callback(
    Output('general', 'value', allow_duplicate=True),
    Output('order-mode', 'value', allow_duplicate=True),
    Input('order-event', 'data'),
    State('general', 'value'),
    prevent_initial_call=True
)
def reorder(event, ids):
    order = (event or {}).get('ids', [])
    return (order, 'custom') if len(order) == len(ids or []) and set(order) == set(ids or []) else (
        no_update,
        no_update
    )

# Synchronize spectrum inspection from map clicks or the calibration table.
@app.callback(
    Output('station', 'value', allow_duplicate=True),
    Input('map-click', 'data'),
    Input('inspectwell', 'n_clicks'),
    State('welltable', 'active_cell'),
    State('welltable', 'derived_virtual_data'),
    prevent_initial_call=True
)
def inspect(data, _, cell, rows):
    if ctx.triggered_id == 'inspectwell':
        if not cell:
            return no_update
        # Prefer the stable ID; the fallback uses the sorted view, not source indices.
        i = cell.get('row_id')
        if i is None:
            n = cell.get('row', -1)
            if not rows or not 0 <= n < len(rows):
                return no_update
            i = rows[n]['Field ID']
    else:
        i = (data or {}).get('id')
    return i if state['db'] is not None and i in state['db'].index else no_update

# Build the browser map payload, including geographic positions, selected stations, calibration
# status and raster overlays.
@app.callback(
    Output('map-payload', 'data'),
    Output('mapstatus', 'children'),
    Input('revision', 'data'),
    Input('path', 'data'),
    Input('corridor', 'data'),
    Input('general', 'value'),
    Input('rasterrev', 'data'),
    Input('georev', 'data'),
    Input('approvals', 'data'),
    Input('fit-result', 'data'),
    Input('custom-equation', 'value'),
    Input('map-preferences', 'data'),
    Input('order-mode', 'value'),
    Input('aoi', 'data'), Input('bhrev', 'data'), Input('bh-map-flags', 'value')
)
def map_payload(
    rev,
    vertices,
    w,
    ordered,
    rr,
    gr,
    approved,
    result,
    custom,
    prefs,
    order_mode='alphabetical', aoi=None, bhrev=0, bh_map_flags=None
):
    full_db = state['db']
    area_error = ''
    try:
        area = polygon(aoi)
    except (ValueError, TypeError) as e:
        area, area_error = None, str(e)
    if area is None:
        return (dict(stations=[], general=[], all_ids=[], selected=[], corridor=None, path=[], aoi=[], boreholes=[], revision=rev, rasters=state['overlaymeta'], preferences=prefs or {}), area_error or 'Draw a mapping area (AOI) before selecting stations or drawing a transect.')
    if full_db is None:
        return (dict(stations=[], general=[], all_ids=[], selected=[], corridor=None, path=[], aoi=aoi, boreholes=[], revision=rev, rasters=state['overlaymeta'], preferences=prefs or {}), 'Load HVSR data.')
    if not valid_corridor_km(w):
        return no_update, 'Invalid corridor width; keeping the displayed map.'
    db = scoped_db(full_db, aoi)
    sec, line = cached_section(db, vertices, w, ordered, order_mode)
    bh = state.get('boreholes')
    holes = []
    map_sources = visible_borehole_sources(bh_map_flags)
    if bh is not None and map_sources:
        area_holes = bh.scope(aoi)
        area_holes = area_holes.loc[area_holes.source.isin(map_sources)]
        holes = [dict(id=str(r.id), source=str(r.source), lat=float(r.lat), lon=float(r.lon))
                 for _, r in area_holes.iterrows()]

    active_calibration = live_calibration_ids(result, approved, custom)
    stations = [
        {
            'id': i,
            'lat': float(r.esrignss_latitude),
            'lon': float(r.esrignss_longitude),
            'loaded': i in state['curves'],
            'quality': r.DATA_QUALITY,
            'well': bool(r.DEPTH2BDRK > 0),
            'active': i in active_calibration
        } for i, r in db.iterrows() if np.isfinite(r.x + r.y)
    ]
    return (
        dict(
            stations=stations,
            general=[i for i in section_ids(ordered, order_mode) if i in db.index],
            aoi=aoi,
            boreholes=holes,
            all_ids=alphabetical_ids(list(db.index)),
            selected=sec.index.tolist(),
            corridor=corridor_geojson(db, line, w),
            path=vertices,
            revision=rev,
            rasters=state['overlaymeta'],
            preferences=prefs or {}
        ),
        f'{len(db)} HVSR stations in AOI; {len(holes)} displayed borehole locations; {len(sec)} selected stations • ' + (
            f'{line.length / 1609.344:.2f} mi drawn path; corridor ±{w / KM_PER_FOOT:,.8g} ft' if line is not None else 'General transect; ' + (
                'custom station order' if order_mode == 'custom' else 'alphabetical station order'
            )
        )
    )
app.clientside_callback(
    ClientsideFunction(namespace='hvsr', function_name='map'),
    Output('map-error', 'children'),
    Input('map-payload', 'data')
)
app.clientside_callback(
    ClientsideFunction(namespace='hvsr', function_name='syncSelection'),
    Output('map-selection-sync', 'data'),
    Input('general', 'value'),
    Input('path', 'data')
)

# ============================================================================
# PEAK INTERPRETATION AND SPECTRUM DISPLAY
# ============================================================================
# The depth power law requires a finite positive coefficient and a negative exponent.
def valid(a, b):
    return all((v is not None and np.isfinite(v) for v in [a, b])) and a > 0 and (b < 0)

# Update the proposed frequency for a station from a selectable spectrum or cross-section point.
# Source database values are not edited.
@app.callback(
    Output('picks', 'data', allow_duplicate=True),
    Input('spectrum', 'clickData'),
    Input('section', 'clickData'),
    Input({'type': 'peak-choice', 'station': ALL}, 'value'),
    State('station', 'value'),
    State('picks', 'data'),
    State('section-action', 'value'),
    prevent_initial_call=True
)
def pick(sc, cs, choices, i, picks, section_action='pick'):
    picks = dict(picks or {})
    trigger = ctx.triggered_id
    if isinstance(trigger, dict) and trigger.get('type') == 'peak-choice':
        if trigger.get('station') != i or not choices or len(choices) != 1:
            return no_update
        f = choices[0]
        if f is None:
            return no_update
        if f == 'database':
            if i not in picks:
                return no_update
            picks.pop(i)
            return picks
        f = float(f)
        if i in picks and np.isclose(picks[i], f, rtol=0, atol=1e-09):
            return no_update
    elif trigger in ('spectrum', 'section'):
        if trigger == 'section' and section_action != 'pick':
            return no_update
        click = sc if trigger == 'spectrum' else cs
        data = click['points'][0].get('customdata') if click else None
        if not isinstance(data, list) or len(data) != 3 or data[2] != 'pick':
            return no_update
        i, f, _ = data
    else:
        return no_update
    if i not in state['curves'] or f is None or (not np.isfinite(f)) or (f <= 0):
        return no_update
    picks[i] = float(f)
    return picks

# Location lookup is separate from the peak-writing callback. No selection, fit or pick changes.
@app.callback(
    Output('map-focus', 'data'), Output('section-locate-status', 'children'),
    Input('spectrum-locate', 'n_clicks'), Input('section', 'clickData'),
    State('section-action', 'value'), State('station', 'value'), State('aoi', 'data'),
    prevent_initial_call=True
)
def locate_on_map(_, click, action, station, aoi):
    trigger = ctx.triggered_id
    data = None
    if trigger == 'section':
        if action != 'locate':
            return no_update, no_update
        data = ((click or {}).get('points') or [{}])[0].get('customdata')
        if not isinstance(data, (list, tuple)) or len(data) != 3 or data[2] not in ('pick', 'locate', 'borehole'):
            return no_update, 'Click an HVSR curve, peak, station reference bar or borehole interval.'
        station = data[0]
    elif trigger != 'spectrum-locate':
        return no_update, no_update
    db = state['db']
    try:
        area = polygon(aoi)
        if area is None:
            return no_update, 'Draw a mapping area before locating a point.'
        if data is not None and data[2] == 'borehole':
            bh = state.get('boreholes')
            if bh is None or data[1] is None:
                return no_update, 'Borehole source is not loaded.'
            scoped = bh.scope(aoi)
            key = int(data[1])
            if key not in scoped.index or str(scoped.loc[key, 'id']) != str(station):
                return no_update, 'Borehole no longer matches the current mapping area.'
            r = scoped.loc[key]
            lat, lon, label = float(r.lat), float(r.lon), str(r.source) + ' borehole: ' + str(r.id)
        else:
            if db is None or station not in scoped_db(db, aoi).index:
                return no_update, 'Station is not in the current mapping area.'
            r = db.loc[station]
            lat, lon, label = float(r.esrignss_latitude), float(r.esrignss_longitude), str(station)
        if not np.isfinite(lat + lon):
            return no_update, 'Point has no usable coordinates.'
        return dict(lat=lat, lon=lon, label=label, nonce=time.time_ns()), 'Located ' + label
    except (ValueError, TypeError, KeyError) as e:
        return no_update, 'Cannot locate point: ' + str(e)


app.clientside_callback(
    ClientsideFunction(namespace='hvsr', function_name='focusPoint'),
    Output('map-focus-status', 'children'), Input('map-focus', 'data'),
    prevent_initial_call=True
)


# Build radio options for database, detected and interpreted peaks; calculate comparison metrics
# using the current equation.
@app.callback(
    Output('peak-bubbles', 'children'),
    Output('pickstatus', 'children'),
    Input('station', 'value'),
    Input('picks', 'data'),
    Input('revision', 'data'),
    Input('a', 'value'),
    Input('b', 'value')
)
def peak_bubbles(i, picks, rev, a, b):
    if i not in state['curves']:
        db = state['db']
        if db is not None and i in db.index:
            m = comparison(db.loc[i], (picks or {}).get(i), a, b)
            return (
                [station_comparison_table(m)],
                f'{i} | {frequency_text(m)} | No matched spectrum'
            )
        return ([], 'No matched spectrum for this station.')
    ps = sorted(candidates(state['curves'][i], 0, np.inf), key=lambda x: x[0])
    r = state['db'].loc[i]
    old = r.FIELD_FREQ
    prop = picks.get(i)
    active = prop if prop is not None else old

    def option(key, label, sub):
        return {
            'value': key,
            'label': html.Span([html.Strong(label), html.Small(sub)], className='peak-label')
        }
    items = [
        option(
            'database',
            frequency_text(comparison(r, None, a, b)).replace(' (frequency error unavailable)', ''),
            'Database peak · restore original'
        )
    ] if np.isfinite(old) and old > 0 else []
    items += [
        option(
            f'{f:.10g}',
            f'{f:.4f} Hz',
            f'Detected · H/V {h:.2f} · prominence {pr:.2f}'
        ) for f, h, pr in ps
    ]
    if prop is not None and (not any((np.isclose(prop, f, atol=1e-08, rtol=0) for f, _, _ in ps))):
        items.append(option(f'{prop:.10g}', f'{prop:.4f} Hz', 'Manual selection'))
    selected = min((f for f, _, _ in ps), key=lambda f: abs(f - prop)) if prop is not None and any(
        (np.isclose(prop, f, atol=1e-08, rtol=0) for f, _, _ in ps)
    ) else prop
    value = f'{selected:.10g}' if selected is not None else 'database' if np.isfinite(old) and old > 0 else None
    # Native Dash radio inputs: no custom click event bridge required.
    radio = dcc.RadioItems(
        id={'type': 'peak-choice', 'station': i},
        options=items,
        value=value,
        className='peak-bubbles',
        labelClassName='peak-bubble',
        inputClassName='peak-radio'
    )
    m = comparison(r, prop, a, b)
    metrics = station_comparison_table(m)
    peak_text = frequency_text(m)
    return (
        [html.H4('Select interpreted frequency'), radio, metrics],
        f'{i} | ' + ('Interpreted: ' if prop is not None else 'Database peak: ') + peak_text
    )

# Format a selected frequency and its applicable reported error for display.
def frequency_text(m):
    f = m['frequency']
    err = m['frequency_error']
    if not np.isfinite(f) or f <= 0:
        return 'No selected frequency'
    return f'{f:.4f} Hz' + (
        f' ± {err:.4f} Hz' if np.isfinite(err) else ' (frequency error unavailable)'
    )

# Present frequency, calculated depths/elevations and independent reference values for the
# inspected station.
def station_comparison_table(m):

    def fmt(v, unit='ft', signed=False):
        return (f'{v:+.1f}' if signed else f'{v:.1f}') + ('%' if unit == '%' else ' ft') if np.isfinite(
            v
        ) else '—'

    def val(key, unit='ft', signed=False, bounds=False):
        v = m[key]
        out = [fmt(v, unit, signed)]
        if bounds and np.isfinite(m['frequency_error']) and np.isfinite(v):
            lo, hi = (m[key + '_low'], m[key + '_high'])
            out.append(html.Small(f'{fmt(lo, unit, signed)} to {fmt(hi, unit, signed)}'))
        return html.Td(out)

    def row(label, *cells):
        return html.Tr([html.Th(label, scope='row'), *cells])
    t = html.Table(
        [
            html.Thead(
                html.Tr(
                    [
                        html.Th(''),
                        html.Th('Calibration Equation'),
                        html.Th('Draft Raster'),
                        html.Th('Reported Log Value')
                    ]
                )
            ),
            html.Tbody(
                [
                    row(
                        'Depth',
                        val('depth', bounds=True),
                        val('draft_depth'),
                        val('well_depth')
                    ),
                    row(
                        'Elevation',
                        val('elevation', bounds=True),
                        val('draft_elevation'),
                        val('well_elevation')
                    ),
                    row(
                        'Depth difference',
                        html.Td('—'),
                        val('draft_diff', signed=True, bounds=True),
                        val('well_diff', signed=True, bounds=True)
                    ),
                    row(
                        'Depth difference (%)',
                        html.Td('—'),
                        val('draft_pct', '%', True, True),
                        val('well_pct', '%', True, True)
                    )
                ]
            )
        ],
        className='station-comparison'
    )
    return html.Div(
        [
            t,
            html.Div(
                'Differences = reference − calculated; % relative to calculated depth. Ranges use reported peak-frequency error only, not total model uncertainty. Reported log elevation is approximate (station DEM − well depth). — = unavailable.',
                className='comparison-note'
            )
        ]
    )

# Redraw the station spectrum using current picks and the full usable recorded frequency band.
@app.callback(
    Output('spectrum', 'figure'),
    Input('revision', 'data'),
    Input('station', 'value'),
    Input('a', 'value'),
    Input('b', 'value'),
    Input('picks', 'data'),
    Input('spectrum-flags', 'value')
)
def render_spectrum(rev, i, a, b, picks, sflags):
    db = state['db']
    sflags = sflags or []
    if db is None or not valid(a, b):
        return no_update
    return spectrum(
        db,
        state['curves'],
        i,
        picks or {},
        a,
        b,
        None,
        None,
        'detected' in sflags,
        'guides' in sflags
    )

# Render the cross section from current inputs; reuse raster profiles until geometry or source
# revisions change.
@app.callback(
    Output('section', 'figure'),
    Output('sectionstatus', 'children'),
    Output('equation', 'children'),
    Input('revision', 'data'),
    Input('path', 'data'),
    Input('general', 'value'),
    Input('corridor', 'data'),
    Input('a', 'value'),
    Input('b', 'value'),
    Input('mode', 'value'),
    Input('width', 'value'),
    Input('flags', 'value'),
    Input('picks', 'data'),
    Input('spacing', 'value'),
    Input('rasterrev', 'data'),
    Input('georev', 'data'),
    Input('fit-result', 'data'),
    Input('distance-units', 'value'),
    Input('bar-width', 'value'),
    Input('alignment', 'value'),
    Input('approvals', 'data'),
    Input('custom-equation', 'value'),
    Input('y-min', 'value'),
    Input('y-max', 'value'),
    Input('order-mode', 'value'),
    Input('aoi', 'data'), Input('bhrev', 'data'), Input('bh-flags', 'value'), Input('bh-width', 'value')
)
def render(
    rev,
    vertices,
    ordered,
    w,
    a,
    b,
    mode,
    width,
    flags,
    picks,
    spacing,
    rr,
    gr,
    result,
    distance_units,
    bar_width,
    alignment,
    approved,
    custom,
    y_min=None,
    y_max=None,
    order_mode='alphabetical', aoi=None, bhrev=0, bh_flags=None, bh_width=9
):
    db = state['db']
    curves = state['curves']
    flags = expanded_layers(flags)
    if db is None or not valid(a, b) or not valid_corridor_km(w) or (width is None) or (width <= 0) or (
        bar_width is None
    ) or (not 0.05 <= bar_width <= 2):
        return (no_update, 'Check numeric settings.', no_update)
    try:
        validate_y_limits(mode, y_min, y_max)
    except ValueError as e:
        return (no_update, str(e), no_update)
    try:
        area = polygon(aoi)
    except (ValueError, TypeError):
        area = None
    subset = scoped_db(db, aoi)
    sec, line = cached_section(subset, vertices if area is not None else [], w, ordered, order_mode)
    prof = None
    geology_profile = None
    station_geology = {}
    err = ''
    spacing = spacing if line is not None else 'equal'
    # Sample the raster centerline only for true-distance sections with references enabled.
    if line is not None and spacing == 'distance' and state['rasters'] and bool({'dem', 'draft'} & flags):
        key = (tuple((tuple(p) for p in vertices)), rev, rr, tuple(sec.index))
        try:
            if state['profile_cache'] is None or state['profile_cache'][0] != key:
                state['profile_cache'] = (key, profile(db, line, state['rasters'], state['factor'], stations=sec))
            prof = state['profile_cache'][1]
            err += profile_qa(prof, visible_section(sec, 'hide' in flags), flags)
        except Exception as e:
            err = f' Raster profile failed: {e}'
    try:
        if state.get('geology'):
            station_geology = sample_station_geology(sec, state['geology'])
            if line is not None and spacing == 'distance' and prof is not None:
                geology_profile = sample_line_geology(line, prof['distance_km'], state['geology'], local_crs=db.attrs['local_crs'])
    except Exception as e:
        err += f' Geology sampling failed: {e}'
    active_calibration = live_calibration_ids(result, approved, custom)
    calibration_ids = set(calibration_wells(db).index)
    count = sum(j in curves and ('active' if j in active_calibration else 'inactive' if j in calibration_ids else 'normal') in flags
                for j in visible_section(sec, 'hide' in flags).index)
    bh_flags = bh_flags or []
    section_sources = visible_borehole_sources(bh_flags)
    logs = []
    bh_note = ' Draw a mapping area on the map first.' if area is None else ''
    bh = state.get('boreholes')
    if section_sources and bh is not None and area is not None:
        if mode == 'frequency':
            bh_note = ' Borehole sticks require an elevation/depth axis.'
        elif spacing == 'equal' and 'paired' not in bh_flags:
            bh_note = ' Calibration logs in equal spacing are hidden.'
        else:
            try:
                if spacing == 'equal':
                    # Only selected, visible calibration stations have an interpretable schematic log position.
                    selected_controls = visible_section(sec, 'hide' in flags)
                    selected_controls = selected_controls.loc[selected_controls.DEPTH2BDRK > 0]
                    logs, missing_elev, unmatched_controls = bh.paired_section(
                        db, selected_controls, aoi, state['rasters'].get('surface'), state['factor'],
                        sources=section_sources
                    )
                else:
                    logs, missing_elev, unmatched_controls = bh.section(
                        db, vertices, line, w, aoi, 'calibration' in bh_flags,
                        list(calibration_wells(db).index), state['rasters'].get('surface'), state['factor'],
                        sources=section_sources
                    )
                drawn_logs = [r for r in logs if mode == 'depth' or np.isfinite(r['elev'])]
                fallback = sum(r['elev_source'].startswith('Reported log') for r in drawn_logs)
                mgs_count = sum(r['source'] == 'MGS' for r in drawn_logs)
                well_count = sum(r['source'] == 'Wellogic' for r in drawn_logs)
                bh_note = f' {len(drawn_logs)} borehole logs shown ({mgs_count} MGS, {well_count} Wellogic; {sum(len(r["intervals"]) for r in drawn_logs)} intervals).'
                if spacing == 'equal' and drawn_logs:
                    bh_note += ' Linked calibration logs are offset left of their stations; horizontal positions are schematic.'
                if mode == 'elevation' and missing_elev:
                    bh_note += f' {missing_elev} logs omitted: no usable surface elevation; load a DEM or use depth mode.'
                if mode == 'elevation' and fallback:
                    bh_note += f' {fallback} logs use reported elevation (datum unverified).'
                overlap_count = sum(r.get('overlap', False) for r in drawn_logs)
                if overlap_count:
                    bh_note += f' {overlap_count} displayed logs contain overlapping source intervals.'
                if unmatched_controls:
                    bh_note += ' Calibration IDs without a unique linked log in the enabled sources/AOI: ' + ', '.join(unmatched_controls) + '.'
            except Exception as e:
                logs = []
                bh_note = f' Borehole section failed: {e}'
    elif section_sources and area is not None:
        bh_note = ' Borehole sources not loaded; see Borehole sources status.'
    return (
        cross_section(
            sec,
            curves,
            picks,
            a,
            b,
            mode,
            None,
            None,
            width,
            'hide' in flags,
            bool({'dem', 'draft', 'well'} & flags),
            spacing,
            prof,
            'candidates' in flags,
            line is not None,
            'labels' in flags,
            distance_units,
            bar_width,
            'horizon' in flags,
            alignment,
            active_calibration,
            y_min,
            y_max,
            boreholes=logs, borehole_width=bh_width or 9,
            borehole_labels='labels' in bh_flags, lithology_legend='legend' in bh_flags,
            calibration_ids=set(calibration_wells(db).index),
            layer_flags=flags,
            section_revision=(rev, tuple(tuple(v) for v in (aoi or [])), tuple(tuple(v) for v in (vertices or [])), tuple(sec.index)),
            geology_profile=geology_profile, station_geology=station_geology
        ),
        f'{len(sec)} selected; {count} spectra shown (full usable frequency range). ' + (
            'Continuous profiles include exact transect vertices and station-projection positions. Open squares mark workbook station elevations; hover to compare loaded raster and centerline values.' if prof else 'Station reference bars; no continuous raster profile in this mode.' if spacing == 'equal' and bool({'dem','draft','well'} & flags) else 'No continuous raster profile displayed.'
        ) + (
            ' Red HVSR horizon uses true station positions; breaks at missing displayed picks; no extrapolation.' if line is not None and spacing == 'distance' and (
                'horizon' in flags
            ) and (mode != 'frequency') else ''
        ) + (
            ' Selected peaks anchored at station locations; unpicked traces use H/V=1.' if alignment == 'peak' else ' Station-centered curves use H/V=1 as baseline.'
        ) + err + bh_note,
        (
            'Custom equation. ' if (result or {}).get('custom') else 'No valid live fit; last coefficients for reference only. ' if not result or 'error' in result else 'Live well fit. '
        ) + f'Calculated depth = {a:.3f} × frequency ^ {b:.4f}; calculated elevation = station DEM − calculated depth. Draft raster is a guide; nearby well depth is an independent reported control. Equation is exploratory until validated.'
    )

# ============================================================================
# CALIBRATION AND LINKED CONTROL CALLBACKS
# ============================================================================
# A checked calibration station must have a matched spectrum, valid frequency and positive
# reported well depth, and cannot be marked bad.
def usable_well(i, r, curves, picks):
    f = picks.get(i, r.FIELD_FREQ)
    return i in curves and (not str(r.DATA_QUALITY).strip().lower().startswith('bad')) and np.isfinite(
        f
    ) and (f > 0) and np.isfinite(r.DEPTH2BDRK) and (r.DEPTH2BDRK > 0)

# Keep the amplitude-width slider and numeric input synchronized.
@app.callback(
    Output('width', 'value'),
    Output('width-slider', 'value'),
    Input('width', 'value'),
    Input('width-slider', 'value')
)
def sync_width(width, slide):
    val = slide if ctx.triggered_id == 'width-slider' else width
    if val is None or not 0.01 <= val <= 3:
        return (no_update, no_update)
    return (val, val)

# Keep the reference-bar width slider and numeric input synchronized.
@app.callback(
    Output('bar-width', 'value'),
    Output('bar-width-slider', 'value'),
    Input('bar-width', 'value'),
    Input('bar-width-slider', 'value')
)
def sync_bar_width(width, slide):
    val = slide if ctx.triggered_id == 'bar-width-slider' else width
    if val is None or not 0.05 <= val <= 2:
        return (no_update, no_update)
    return (val, val)

# Resolve checked well controls and either fit depth-space power-law coefficients or use the
# manually entered custom equation. Preserve reference coefficients if the fit fails.
@app.callback(
    Output('approvals', 'data'),
    Output('fit-result', 'data'),
    Output('a', 'value'),
    Output('b', 'value'),
    Output('approvalstatus', 'children'),
    Output('a', 'disabled'),
    Output('b', 'disabled'),
    Output('a-slider', 'value'),
    Output('b-slider', 'value'),
    Output('a-slider', 'disabled'),
    Output('b-slider', 'disabled'),
    Output('a-slider', 'max'),
    Input('welltable', 'selected_rows'),
    Input('picks', 'data'),
    Input('revision', 'data'),
    Input('custom-equation', 'value'),
    Input('a', 'value'),
    Input('b', 'value'),
    Input('a-slider', 'value'),
    Input('b-slider', 'value')
)
def live_fit(selected, picks, rev, custom, a, b, sa, sb):
    db = state['db']
    approved = {}
    blocked = []
    manual = 'custom' in (custom or [])
    if db is not None:
        wells = calibration_wells(db)
        for n in selected or []:
            if not 0 <= n < len(wells):
                continue
            i = wells.index[n]
            r = wells.loc[i]
            if not usable_well(i, r, state['curves'], picks or {}):
                blocked.append(i)
                continue
            approved[i] = float((picks or {}).get(i, r.FIELD_FREQ))
    msg = f'{len(approved)} eligible checked controls.' + (
        ' Skipped (Bad data, missing spectrum or frequency): ' + ', '.join(blocked) if blocked else ''
    )
    # Custom mode permits coefficient inputs; checked well pairs remain reference observations only.
    if manual:
        aa = sa if ctx.triggered_id == 'a-slider' else a
        bb = sb if ctx.triggered_id == 'b-slider' else b
        if not valid(aa, bb) or not -4 <= bb <= -0.001 or aa < 1:
            return (
                approved,
                {'error': 'Enter valid custom coefficients (a ≥ 1, −4 ≤ b ≤ −0.001).'},
                no_update,
                no_update,
                msg,
                False,
                False,
                no_update,
                no_update,
                False,
                False,
                no_update
            )
        result = {'custom': True, 'a': aa, 'b': bb}
        msg += ' Custom equation active; checked wells are comparison points, not fit controls.'
    else:
        try:
            # Fit to the eligible checked station frequency and reported well depth pairs.
            pairs = [(f, db.loc[i].DEPTH2BDRK) for i, f in approved.items()]
            aa, bb, rmse = fit_calibration(pairs, 'power')
            result = {'a': aa, 'b': bb, 'rmse': rmse}
            msg += ' Live power-law fit active.'
        except Exception as e:
            # retain last coefficients for context, but do not label them a live fit
            return (
                approved,
                {'error': str(e)},
                no_update,
                no_update,
                msg + ' No valid live fit; last coefficients shown for reference only. Enable Custom Equation to edit.',
                True,
                True,
                no_update,
                no_update,
                True,
                True,
                no_update
            )
    return (
        approved,
        result,
        aa,
        bb,
        msg,
        not manual,
        not manual,
        aa,
        bb,
        not manual,
        not manual,
        max(2000, math.ceil(aa * 1.1 / 100) * 100)
    )

# Display checked and excluded well pairs and the current equation on log-log axes. Calculate R²
# and RMSE in depth space, not log space.
@app.callback(
    Output('fitstatus', 'children'),
    Output('fitplot', 'figure'),
    Input('fit-result', 'data'),
    Input('approvals', 'data'),
    Input('a', 'value'),
    Input('b', 'value'),
    Input('picks', 'data')
)
def fit_view(result, approved, a, b, picks):
    import plotly.graph_objects as go
    fig = go.Figure()
    db = state['db']
    approved = approved or {}
    picks = picks or {}
    allf = []
    fs = np.array([])
    ds = np.array([])
    if db is not None:
        wells = calibration_wells(db)
        excluded = [
            (i, picks.get(i, r.FIELD_FREQ)) for i, r in wells.iterrows() if i not in approved and np.isfinite(
                picks.get(i, r.FIELD_FREQ)
            ) and (picks.get(i, r.FIELD_FREQ) > 0)
        ]
        if excluded:
            allf.extend((f for _, f in excluded))
            fig.add_scatter(
                x=[f for _, f in excluded],
                y=[db.loc[i].DEPTH2BDRK for i, _ in excluded],
                text=[i for i, _ in excluded],
                mode='markers',
                name='Unchecked / ineligible wells',
                marker=dict(symbol='circle-open', size=8, color='#88939b')
            )
        if approved:
            fs = np.array(list(approved.values()))
            ds = np.array([db.loc[i].DEPTH2BDRK for i in approved])
            allf.extend(fs)
            fig.add_scatter(
                x=fs,
                y=ds,
                text=list(approved),
                mode='markers',
                name='Checked well pairs',
                marker=dict(size=9, color='#2677ab')
            )
    msg = (result or {}).get('error', 'Select reviewed controls to fit.')
    if result and 'error' not in result and valid(a, b):
        lo = min(allf) * 0.8 if allf else 0.5
        hi = max(allf) * 1.2 if allf else 20
        f = np.geomspace(lo, hi, 160)
        fig.add_scatter(
            x=f,
            y=a * f ** b,
            name='Custom equation' if result.get('custom') else 'Live fit',
            line=dict(color=CALIBRATION_TRACE_COLOR, width=2)
        )
        # Compute residual statistics in physical depth units, even though the plot axes are logarithmic.
        sse = float(np.sum((a * fs ** b - ds) ** 2))
        sst = float(np.sum((ds - ds.mean()) ** 2)) if len(ds) else 0.0
        r2 = 1 - sse / sst if len(ds) > 1 and sst > 0 else None
        rmse = math.sqrt(sse / len(ds)) if len(ds) else None
        fig.add_annotation(
            x=0.98,
            y=0.98,
            xref='paper',
            yref='paper',
            xanchor='right',
            yanchor='top',
            align='right',
            showarrow=False,
            bgcolor='rgba(255,255,255,.88)',
            text=f'D = {a:.3f} f<sup>{b:.4f}</sup><br>R² = ' + (
                f'{r2:.3f}' if r2 is not None else 'N/A'
            )
        )
        msg = ('Custom equation' if result.get('custom') else 'Live fit') + f' | {len(approved)} checked pairs' + (
            f' | depth-space RMSE {rmse:.1f} ft' if rmse is not None else ''
        )
    fig.update_layout(
        template='plotly_white',
        height=290,
        xaxis=dict(type='log', title='Frequency (Hz)'),
        yaxis=dict(type='log', title='Reported well depth (ft)'),
        margin=dict(l=60, r=20, t=14, b=65),
        legend=dict(orientation='h', y=-0.24, font=dict(size=10))
    )
    return (msg, fig)

# ============================================================================
# REVIEW TABLES AND EXCEL EXPORT
# ============================================================================
# Compute the selected frequency, power-law depth and station-relative elevation. These legacy
# differences use calculated minus draft, with draft as denominator.
def calculations(r, i, picks, a, b):
    proposed = (picks or {}).get(i, np.nan)
    f = proposed if np.isfinite(proposed) else r.FIELD_FREQ
    usable = not str(r.DATA_QUALITY).strip().lower().startswith('bad') and np.isfinite(f) and (
        f > 0
    ) and valid(a, b)
    d = float(a * f ** b) if usable else np.nan
    elev = r.ELEVATION - d
    draft = r.ELEVATION - r.BedrockRaster_PredictedFt
    delta = d - draft if np.isfinite(draft) and draft > 0 else np.nan
    pct = 100 * delta / draft if np.isfinite(delta) and draft > 0 else np.nan
    return (
        f,
        d,
        elev,
        draft,
        delta,
        pct,
        'Interpreted' if np.isfinite(proposed) else 'Database' if np.isfinite(f) and f > 0 else 'None'
    )

# Only successful live-fit controls receive active calibration trace styling; custom mode uses no
# live fit.
def live_calibration_ids(result, approved, custom=None):
    if not result or 'error' in result or result.get('custom') or ('custom' in (custom or [])):
        return set()
    return set(approved or {})

# Build the section review in its requested order and the full calibration well table. Preserve
# legacy comparison conventions in these columns.
def tables(picks, a, b, approved, result=None, review_ids=None):
    db = state['db']
    out = []
    wells = []
    approved = approved or {}
    picks = picks or {}
    result = result or {}
    active = 'error' not in result and bool(result) and (not result.get('custom'))
    review_ids = list(review_ids or [])
    review_set = set(review_ids)
    review_rows = {}
    for i, r in db.iterrows():
        p = picks.get(i, np.nan)
        f, d, e, draft, delta, pct, source = calculations(r, i, picks, a, b)
        row = {
            'Field ID': i,
            'Quality': r.DATA_QUALITY,
            'Spectrum loaded': i in state['curves'],
            'Checked / eligible': i in approved,
            'Database Hz': r.FIELD_FREQ,
            'Proposed Hz': p,
            'Selected Hz': f,
            'Peak source': source,
            'Used in fit Hz': approved.get(i, np.nan) if active else np.nan,
            'Calculated depth ft': d,
            'Calculated elevation ft': e,
            'Reported well depth ft': r.DEPTH2BDRK,
            'Approx. well bedrock elevation ft': r.ELEVATION - r.DEPTH2BDRK if r.DEPTH2BDRK > 0 else np.nan,
            'Calc − well depth ft': d - r.DEPTH2BDRK if r.DEPTH2BDRK > 0 else np.nan,
            'Draft raster elevation ft': r.BedrockRaster_PredictedFt,
            'Draft raster depth ft': draft,
            'Calc − raster depth ft': delta,
            'Calc − raster depth %': pct,
            'DEM station ft': r.ELEVATION
        }
        if i in review_set:
            review_rows[i] = row
        if r.DEPTH2BDRK > 0:
            wells.append({**row, 'Calibration Well ID': calibration_well_id(r)})
    wells.sort(key=lambda row: field_id_key(row['Field ID']))
    return ([review_rows[i] for i in review_ids if i in review_rows], wells)

# Convert data to Dash records and column metadata; missing values become JSON-compatible nulls.
def td(rows):
    df = pd.DataFrame(rows).round(3)
    return (
        df.astype(object).where(pd.notna(df), None).to_dict('records'),
        [{'name': c, 'id': c} for c in df.columns]
    )

# Refresh the review table from the visible section selection and assign numeric column types for
# native sorting.
@app.callback(
    Output('picktable', 'data'),
    Output('picktable', 'columns'),
    Output('review-status', 'children'),
    Input('picks', 'data'),
    Input('a', 'value'),
    Input('b', 'value'),
    Input('approvals', 'data'),
    Input('revision', 'data'),
    Input('fit-result', 'data'),
    Input('path', 'data'),
    Input('general', 'value'),
    Input('corridor', 'data'),
    Input('flags', 'value'),
    Input('order-mode', 'value'), Input('aoi', 'data')
)
def show_review(
    picks,
    a,
    b,
    approved,
    rev,
    result,
    vertices,
    ordered,
    w,
    flags,
    order_mode='alphabetical', aoi=None
):
    db = state['db']
    if db is None or not valid(a, b):
        return ([], [], 'Load data and enter valid equation settings.')
    if not valid_corridor_km(w):
        return no_update, no_update, 'Invalid corridor width; keeping the displayed review.'
    else:
        sec, line = cached_section(scoped_db(db, aoi), vertices if aoi else [], w, ordered, order_mode)
        review_ids = list(visible_section(sec, 'hide' in (flags or [])).index)
        msg = (
            f"{len(review_ids)} stations in current cross-section selection ("
            f"{sum(i in state['curves'] for i in review_ids)} with loaded spectra). "
            "Includes unchanged database peaks and stations without a pick; "
            "Excel export still includes every source record."
        )
    p, _ = tables(picks, a, b, approved, result, review_ids)
    data, cols = td(p)
    text_fields = {'Field ID', 'Quality', 'Peak source'}
    flag_fields = {'Spectrum loaded', 'Checked / eligible'}
    for col in cols:
        col['type'] = 'text' if col['id'] in text_fields else 'any' if col['id'] in flag_fields else 'numeric'
    return (data, cols, msg)

# Refresh the calibration workspace in canonical alphabetical order. Native header
# sorting is view-only; stable row IDs and original indices preserve checkboxes.
@app.callback(
    Output('welltable', 'data'),
    Output('welltable', 'columns'),
    Input('picks', 'data'),
    Input('a', 'value'),
    Input('b', 'value'),
    Input('approvals', 'data'),
    Input('revision', 'data'),
    Input('fit-result', 'data')
)
def show_wells(picks, a, b, approved, rev, result):
    if state['db'] is None or not valid(a, b):
        return ([], [])
    _, w = tables(picks, a, b, approved, result)
    cols = [
        'Field ID',
        'Calibration Well ID',
        'Quality',
        'Spectrum loaded',
        'Database Hz',
        'Proposed Hz',
        'Selected Hz',
        'Peak source',
        'Used in fit Hz',
        'Reported well depth ft',
        'Calculated depth ft',
        'Calc − well depth ft',
        'Calc − raster depth ft',
        'Calc − raster depth %'
    ]
    w = [{**{k: r[k] for k in cols}, 'id': r['Field ID']} for r in w]
    wd, wc = td(w)
    text_fields = {'Field ID', 'Calibration Well ID', 'Quality', 'Peak source'}
    for col in wc:
        col['type'] = (
            'text' if col['id'] in text_fields
            else 'any' if col['id'] == 'Spectrum loaded'
            else 'numeric'
        )
    return (wd, [c for c in wc if c['id'] != 'id'])

# Copy the original workbook and append interpretation fields for every source record, rejecting
# collisions with existing field names.
def export_frame(p, a, b, approved, result, selected):
    db = state['db']
    df = state['original'].copy()
    p = p or {}
    approved = approved or {}
    result = result or {}
    wells = calibration_wells(db)
    checked = {wells.index[n] for n in selected or [] if 0 <= n < len(wells)}
    active = bool(result) and 'error' not in result and (not result.get('custom'))
    status = 'Custom' if result.get('custom') and 'error' not in result else 'Live well fit' if active else 'Reference only — no valid fit'
    rows = []
    for i, r in db.iterrows():
        f, d, e, draft, delta, pct, source = calculations(r, i, p, a, b)
        used = active and i in approved
        rows.append(
            {
                'HVSR_SpectrumLoaded': i in state['curves'],
                'HVSR_CalibrationSelected': i in checked,
                'HVSR_CalibrationUsed': used,
                'HVSR_CalibrationHz': approved[i] if used else np.nan,
                'HVSR_SelectedHz': f if np.isfinite(f) and f > 0 else np.nan,
                'HVSR_PeakSource': source,
                'HVSR_EquationMode': status,
                'HVSR_Equation': f'D = {a:.12g} * f ^ ({b:.12g})',
                'HVSR_CalibrationA': a,
                'HVSR_CalibrationB': b,
                'HVSR_CalcDTB_ft': d,
                'HVSR_CalcBedrockElev_ft': e,
                'HVSR_DraftDTB_ft': draft,
                'HVSR_DraftBedrockElev_ft': r.BedrockRaster_PredictedFt,
                'HVSR_DTBDeviation_ft': delta,
                'HVSR_DTBDeviation_pct': pct,
                'HVSR_ElevDeviation_ft': e - r.BedrockRaster_PredictedFt,
                **export_comparison(comparison(r, p.get(i), a, b))
            }
        )
    added = pd.DataFrame(rows, index=df.index)
    # Do not overwrite existing workbook fields if an interpretation export is loaded as source.
    collision = set(df.columns) & set(added.columns)
    if collision:
        raise ValueError('Source already contains export field(s): ' + ', '.join(sorted(collision)))
    return pd.concat([df, added], axis=1)

# Download the complete database with interpretation fields; table sorting and section selection
# do not restrict the export.
@app.callback(
    Output('download', 'data'),
    Input('export', 'n_clicks'),
    State('picks', 'data'),
    State('a', 'value'),
    State('b', 'value'),
    State('approvals', 'data'),
    State('fit-result', 'data'),
    State('welltable', 'selected_rows'),
    prevent_initial_call=True
)
def export(_, p, a, b, approved, result, selected):
    if state['db'] is None or not valid(a, b):
        return no_update
    return dcc.send_data_frame(
        export_frame(p, a, b, approved, result, selected).to_excel,
        'HVSR_full_database_interpretations.xlsx',
        index=False,
        engine='openpyxl'
    )
# Project state is an explicit portable JSON snapshot, not a database update.
# Persist control IDs and their value/data properties; do not embed workbook, ASCII or raster contents.
PROJECT_FIELDS = [
    ('dbpath', 'value'),
    ('ascpath', 'value'),
    ('surface', 'value'),
    ('bedrock', 'value'),
    ('drift', 'value'),
    ('sg-shape', 'value'),
    ('sg-lyrx', 'value'),
    ('bg-shape', 'value'),
    ('bg-lyrx', 'value'),
    ('units', 'value'),
    ('path', 'data'),
    ('general', 'value'),
    ('station', 'value'),
    ('corridor', 'data'),
    ('spacing', 'value'),
    ('mode', 'value'),
    ('width', 'value'),
    ('flags', 'value'),
    ('spectrum-flags', 'value'),
    ('custom-equation', 'value'),
    ('a', 'value'),
    ('b', 'value'),
    ('picks', 'data'),
    ('map-preferences', 'data'),
    ('distance-units', 'value'),
    ('bar-width', 'value'),
    ('alignment', 'value'),
    ('y-min', 'value'),
    ('y-max', 'value'),
    ('order-mode', 'value'),
    ('aoi', 'data'),
    ('bh-loc-path', 'value'),
    ('bh-lith-path', 'value'),
    ('well-loc-path', 'value'),
    ('well-lith-path', 'value'),
    ('bh-flags', 'value'),
    ('bh-map-flags', 'value'),
    ('bh-width', 'value')
]

# ============================================================================
# PROJECT SAVE AND RESTORE
# ============================================================================
# Serialize control values, station picks and stable well IDs to a portable JSON snapshot
# referencing local source paths.
@app.callback(
    Output('project-download', 'data'),
    Input('save-project', 'n_clicks'),
    *[State(k, prop) for k, prop in PROJECT_FIELDS],
    State('welltable', 'selected_rows'),
    prevent_initial_call=True
)
def save_project(_, *values):
    project = dict(zip([k for k, _ in PROJECT_FIELDS], values[:-1]))
    db = state['db']
    wells = calibration_wells(db) if db is not None else []
    project['well_ids'] = [str(wells.index[n]) for n in values[-1] or [] if 0 <= n < len(wells)]
    project['schema_version'] = 1
    project['application'] = 'MGS HVSR Plotter'
    project['version'] = '0.34'
    return dict(
        content=json.dumps(project, indent=2, allow_nan=False),
        filename='MGS_HVSR_project.json',
        type='application/json'
    )
# Additional outputs required to rebuild the interface after restoring the persisted project.
RESTORE_EXTRA = [
    ('revision', 'data'),
    ('status', 'children'),
    ('issues', 'children'),
    ('welltable', 'selected_rows'),
    ('rasterrev', 'data'),
    ('rasterstatus', 'children'),
    ('georev', 'data'),
    ('geologystatus', 'children'),
    ('a-slider', 'value'),
    ('b-slider', 'value'),
    ('a-slider', 'max'),
    ('width-slider', 'value'),
    ('bar-width-slider', 'value'),
    ('corridor-width', 'value')
]

# Validate the JSON and reopen source files before replacing application state. Supply defaults
# for older projects and reconcile saved IDs against the current workbook.
@app.callback(
    *[Output(k, prop, allow_duplicate=True) for k, prop in PROJECT_FIELDS + RESTORE_EXTRA],
    Output('project-status', 'children'),
    Output('load-project', 'contents'),
    Input('load-project', 'contents'),
    State('revision', 'data'),
    State('rasterrev', 'data'),
    prevent_initial_call=True
)
def restore_project(contents, rev, rr):
    if not contents:
        return [no_update] * (len(PROJECT_FIELDS) + len(RESTORE_EXTRA) + 2)
    try:
        if len(contents) > 10000000:
            raise ValueError('Project file too large.')
        project = json.loads(
            base64.b64decode(contents.split(',', 1)[1], validate=True).decode('utf-8')
        )
        if project.get('schema_version') != 1 or project.get('application') != 'MGS HVSR Plotter':
            raise ValueError('Unsupported project JSON.')
        project.setdefault('distance-units', 'mi')
        project.setdefault('bar-width', 0.3)
        project.setdefault('alignment', 'peak')
        project.setdefault('y-min', None)
        project.setdefault('y-max', None)
        # Preserve legacy saved ordering.
        project.setdefault('order-mode', 'custom')
        project.setdefault('aoi', [])
        project.setdefault('bh-loc-path', default_workbook('BH_Loc', '.xls'))
        project.setdefault('bh-lith-path', default_workbook('BH_Lith', '.xls'))
        project.setdefault('well-loc-path', default_workbook('Wellogic_Loc'))
        project.setdefault('well-lith-path', default_workbook('Wellogic_Lith'))
        project.setdefault('sg-shape', '')
        project.setdefault('sg-lyrx', '')
        project.setdefault('bg-shape', '')
        project.setdefault('bg-lyrx', '')
        migrate_borehole_flags(project)
        if project.get('version') not in ('0.24', '0.25', '0.26', '0.27', '0.28', '0.29', '0.30', '0.31', '0.32', '0.33', '0.34') and isinstance(project['bh-flags'], list) and 'paired' not in project['bh-flags']:
            project['bh-flags'].append('paired')
        project.setdefault('bh-width', 9)
        polygon(project['aoi'])
        if not isinstance(project['bh-width'], (int, float)) or not 2 <= project['bh-width'] <= 25:
            raise ValueError('Invalid borehole stick width.')
        if project['order-mode'] not in ('alphabetical', 'custom'):
            raise ValueError('Invalid station order mode.')
        if project['alignment'] not in ('peak', 'station'):
            raise ValueError('Invalid trace alignment.')
        if project.get('version') not in (
            '0.11',
            '0.12',
            '0.13',
            '0.14',
            '0.15',
            '0.16',
            '0.17',
            '0.18',
            '0.19',
            '0.20', '0.21', '0.22', '0.23', '0.24', '0.25', '0.26', '0.27', '0.28', '0.29', '0.30', '0.31', '0.32', '0.33', '0.34'
        ) and isinstance(project.get('flags'), list) and ('horizon' not in project['flags']):
            project['flags'].append('horizon')
        if project.get('version') not in ('0.23', '0.24', '0.25', '0.26', '0.27', '0.28', '0.29', '0.30', '0.31', '0.32', '0.33', '0.34') and isinstance(project.get('flags'), list):
            old_flags = set(project['flags'])
            project['flags'] = sorted(expanded_layers(old_flags) | {'normal','active','inactive','baselines','database-peaks','interpreted-peaks','ties','legend'})
        if project['distance-units'] not in ('mi', 'ft') or not 0.05 <= float(project['bar-width']) <= 2:
            raise ValueError('Invalid distance units or reference width.')
        project['bar-width'] = float(project['bar-width'])
        for k, _ in PROJECT_FIELDS:
            if k not in project:
                raise ValueError('Missing project field: ' + k)
        for k in ['dbpath', 'ascpath', 'surface', 'bedrock', 'drift', 'sg-shape', 'sg-lyrx', 'bg-shape', 'bg-lyrx', 'bh-loc-path', 'bh-lith-path', 'well-loc-path', 'well-lith-path']:
            if not isinstance(project[k], str):
                raise ValueError('Invalid source path: ' + k)
        if project['units'] not in ('ft', 'm') or project['spacing'] not in ('equal', 'distance') or project[
            'mode'
        ] not in ('elevation', 'depth', 'frequency'):
            raise ValueError('Invalid display settings.')
        validate_y_limits(project['mode'], project['y-min'], project['y-max'])
        for k, choices in [
            ('flags', {k for _, k in SECTION_LAYER_OPTIONS}),
            ('spectrum-flags', {'guides', 'detected'}),
            ('custom-equation', {'custom'}),
            ('bh-flags', {'mgs', 'wellogic', 'calibration', 'paired', 'labels', 'legend'}),
            ('bh-map-flags', {'mgs', 'wellogic'})
        ]:
            if not isinstance(project[k], list) or not set(project[k]) <= choices:
                raise ValueError('Invalid ' + k)
        a, b, w, c = [float(project[k]) for k in ('a', 'b', 'width', 'corridor')]
        if not valid(a, b) or a < 1 or (not -4 <= b <= -0.001) or (not 0.01 <= w <= 3) or (
            not math.isfinite(c)
        ) or (c < 0):
            raise ValueError('Invalid equation, amplitude or corridor.')
        # Older projects stored kilometre widths without the new feet limits.
        saved_corridor = c
        c = min(CORRIDOR_MAX_FT * KM_PER_FOOT, max(CORRIDOR_MIN_FT * KM_PER_FOOT, c))
        project.update(a=a, b=b, width=w, corridor=c)
        path = project['path']
        if not isinstance(path, list) or len(path) > 20000 or any(
            (
                not isinstance(p, list) or len(p) != 2 or (
                    not all((isinstance(v, (int, float)) and math.isfinite(v) for v in p))
                ) or (abs(p[0]) > 180) or (abs(p[1]) > 90) for p in path
            )
        ):
            raise ValueError('Invalid transect vertices.')
        if not isinstance(project['picks'], dict) or not isinstance(project['general'], list) or (
            not isinstance(project.get('well_ids'), list)
        ):
            raise ValueError('Invalid saved station selections.')
        if not isinstance(project['map-preferences'], dict):
            raise ValueError('Invalid map preferences.')
        # Validate/reopen data before changing application state.
        db, original = read_database(project['dbpath'], return_original=True)
        if not Path(project['ascpath']).is_dir():
            raise ValueError('Saved ASCII folder not found.')
        curves, issues, report = load_spectra(project['ascpath'], db, return_report=True)
        # Reconcile saved station IDs and picks against the newly loaded datasets.
        old_general = project['general']
        project['general'] = list(
            dict.fromkeys((i for i in old_general if isinstance(i, str) and i in db.index))
        )
        saved_picks = project['picks']
        project['picks'] = {
            i: float(f) for i, f in saved_picks.items() if i in curves and isinstance(
                f,
                (int, float)
            ) and math.isfinite(f) and (f > 0)
        }
        # A saved AOI restricts the map and section, but never the full source export.
        if project['aoi']:
            in_area = filter_stations(db, project['aoi'])
            project['general'] = [i for i in project['general'] if i in in_area.index]
        if len(path) < 2:
            project['spacing'] = 'equal'
        if project['station'] not in db.index:
            project['station'] = next(
                iter(alphabetical_ids(list(curves))),
                alphabetical_ids(list(db.index))[0]
            )
        wells = calibration_wells(db)
        selected = [n for n, i in enumerate(wells.index) if i in project['well_ids']]
        opt = station_options(db, curves)
        state.update(
            db=db,
            original=original,
            curves=curves,
            profile_cache=None,
            selection_cache=None,
            aoi_cache=None,
            import_report=report
        )
        raster_rev, raster_msg = load_rasters(
            None,
            project['surface'],
            project['bedrock'],
            project['drift'],
            project['units'],
            rr or 0
        )
        geo_rev, geo_msg = load_geology(
            None,
            project['sg-shape'],
            project['sg-lyrx'],
            project['bg-shape'],
            project['bg-lyrx'],
            0
        )
        status = import_status(db, report)
        skipped = len(old_general) - len(project['general']) + len(saved_picks) - len(
            project['picks']
        ) + len(project['well_ids']) - len(selected)
        msg = 'Project loaded.' + (
            f' {skipped} saved selections/picks no longer match source data.' if skipped else ''
        )
        if c != saved_corridor:
            msg += ' Saved corridor was outside the new range; adjusted to ' + corridor_width_text(c) + '.'
        return [project[k] for k, _ in PROJECT_FIELDS] + [
            (rev or 0) + 1,
            status,
            '\n'.join(issues) or 'No import issues.',
            selected,
            raster_rev,
            raster_msg,
            geo_rev,
            geo_msg,
            a,
            b,
            max(2000, math.ceil(a * 1.1 / 100) * 100),
            w,
            project['bar-width'],
            corridor_input_feet(c),
            msg,
            None
        ]
    except Exception as e:
        return [no_update] * (len(PROJECT_FIELDS) + len(RESTORE_EXTRA)) + [
            f'Project load failed: {e}',
            None
        ]
# Start the local Waitress server with eight worker threads.
if __name__ == '__main__':
    from waitress import serve
    print('MGS HVSR Plotter v0.34 — http://127.0.0.1:8050/ (Waitress WSGI)')
    serve(app.server, host='127.0.0.1', port=8050, threads=8)
