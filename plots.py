"""Plotly spectra and transect views, with read-only borehole logs."""
from html import escape
from hashlib import sha1
from boreholes import LITH_COLORS
import numpy as np
import plotly.graph_objects as go
from hvsr_data import candidates, eligible_quality

def base(fig,**kw):
    fig.update_layout(template='plotly_white',margin=dict(l=58,r=18,t=16,b=62),**kw)
    return fig

UNKNOWN_GEOLOGY_COLOR = "#4d4d4d"
UNKNOWN_GEOLOGY_LABEL = "Unknown"

# A narrow charcoal casing increases contrast without changing unit colors.
# Both traces share a legend group, so hiding a unit also hides its outline.
SURFACE_LINE_WIDTH = 2.8
SURFACE_OUTLINE_WIDTH = 4.4
SURFACE_OUTLINE_COLOR = '#2f2f2f'

def _add_outlined_surfaces(fig, traces):
    """Draw casings first, then the real lines; only real lines own hover/click data."""
    traces = list(traces)
    for trace in traces:
        trace.legendgroup = trace.legendgroup or 'surface:' + trace.name
        trace.line.width = SURFACE_LINE_WIDTH
        fig.add_trace(go.Scattergl(
            x=trace.x, y=trace.y, mode='lines',
            line=dict(color=SURFACE_OUTLINE_COLOR, width=SURFACE_OUTLINE_WIDTH,
                      dash=trace.line.dash or 'solid'),
            name=trace.name, legendgroup=trace.legendgroup,
            showlegend=False, hoverinfo='skip', connectgaps=False))
    for trace in traces:
        fig.add_trace(trace)


def _safe_geo(unit, label, color):
    label = label or unit or UNKNOWN_GEOLOGY_LABEL
    return (unit or UNKNOWN_GEOLOGY_LABEL, label, color or UNKNOWN_GEOLOGY_COLOR)

def _categorical_segments(x, y, labels, colors):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    n = min(len(x), len(y), len(labels or []), len(colors or []))
    for i in range(n - 1):
        vals = [x[i], x[i + 1], y[i], y[i + 1]]
        if not np.all(np.isfinite(vals)):
            continue
        yield i, [float(x[i]), float(x[i + 1])], [float(y[i]), float(y[i + 1])], labels[i], colors[i]

def _add_categorical_line(fig, x, y, labels, colors, prefix, dash='solid', width=2.6):
    # Group disjoint segments by unit instead of making a WebGL trace for
    # every raster sampling interval. None separators preserve gaps.
    groups = {}
    for _, xs, ys, label, color in _categorical_segments(x, y, labels, colors):
        _, label, color = _safe_geo(label, label, color)
        xx, yy = groups.setdefault((label, color), ([], []))
        if xx and xx[-1] == xs[0] and yy[-1] == ys[0]:
            xx.append(xs[1]); yy.append(ys[1])
        else:
            if xx:
                xx.append(None); yy.append(None)
            xx.extend(xs); yy.extend(ys)
    traces = []
    for (label, color), (xx, yy) in groups.items():
        traces.append(go.Scattergl(
            x=xx, y=yy, mode='lines',
            line=dict(color=color, width=width, dash=dash),
            name=f"{prefix} — {label}",
            hovertemplate=f"{prefix}<br>{escape(str(label))}<br>%{{y:.1f}}<extra></extra>",
            connectgaps=False
        ))
    _add_outlined_surfaces(fig, traces)

def _add_horizon_by_unit(fig, horizon, station_geology, prefix='HVSR interpreted bedrock'):
    shown = set()
    traces = []
    for left, right in zip(horizon, horizon[1:]):
        if left is None or right is None:
            continue
        info = station_geology.get(left[2], {}) if station_geology else {}
        unit, label, color = _safe_geo(info.get('bedrock_unit'), info.get('bedrock_label'), info.get('bedrock_color'))
        name = f"{prefix} — {label}"
        traces.append(go.Scattergl(
            x=[left[0], right[0]], y=[left[1], right[1]], mode='lines',
            line=dict(color=color, width=2.6), name=name,
            customdata=[[left[2], left[3], 'locate'], [right[2], right[3], 'locate']],
            hovertemplate='%{customdata[0]}<br>Selected peak %{customdata[1]:.4f} Hz<br>' + label + '<br>%{y:.1f} ft<extra>HVSR interpretation</extra>',
            showlegend=name not in shown, connectgaps=False
        ))
        shown.add(name)
    _add_outlined_surfaces(fig, traces)

def station_map(db,curves,section,start,end):
    fig=go.Figure()
    selected=set(section.index)
    fig.add_trace(go.Scatter(x=db.x/1000,y=db.y/1000,mode='markers',customdata=db.FIELDID,text=db.FIELDID,hovertemplate='%{text}<extra></extra>',marker=dict(size=9,color=['#227d99' if i in curves else '#b6bec6' for i in db.index]),name='Stations (blue = loaded)'))
    if not section.empty:
        fig.add_trace(go.Scatter(x=section.x/1000,y=section.y/1000,mode='markers',customdata=section.FIELDID,text=section.FIELDID,hovertemplate='%{text}<extra></extra>',marker=dict(size=14,symbol='circle-open',color='#d17d32'),name='Corridor'))
    if start in db.index and end in db.index:
        rows=db.loc[[start,end]];fig.add_trace(go.Scatter(x=rows.x/1000,y=rows.y/1000,mode='lines',line=dict(color='#c65043'),name='Transect',hoverinfo='skip'))
    fig.update_yaxes(scaleanchor='x',scaleratio=1,title='Local northing (km)');fig.update_xaxes(title='Local easting (km)')
    return base(fig,height=305,showlegend=True,legend=dict(orientation='h'))

def spectral_mask(arr,fmin=None,fmax=None):
    """Full usable recorded frequency range unless explicit bounds are supplied."""
    f,h=arr[:,:2].T
    keep=np.isfinite(f)&np.isfinite(h)&(f>0)&(h>0)
    if fmin is not None:keep&=f>=fmin
    if fmax is not None:keep&=f<=fmax
    return keep

def spectrum(db,curves,i,picks,a,b,fmin,fmax,show_detected=False,show_guides=True):
    fig=go.Figure()
    if i not in curves:
        fig.add_annotation(text='No matched spectrum loaded',showarrow=False);return base(fig,height=305)
    r=db.loc[i]; arr=curves[i]; f,h,sd=arr[:,:3].T
    keep=spectral_mask(arr,fmin,fmax); f,h,sd=f[keep],h[keep],sd[keep]
    if not len(f):
        fig.add_annotation(text='No spectral samples in the selected frequency band',showarrow=False);return base(fig,height=305)
    fmin,fmax=float(f[0]),float(f[-1])
    fig.add_trace(go.Scatter(x=f,y=np.maximum(h-sd,0),line=dict(width=0),hoverinfo='skip',showlegend=False))
    fig.add_trace(go.Scatter(x=f,y=h+sd,line=dict(width=0),fill='tonexty',fillcolor='rgba(39,118,165,.14)',hoverinfo='skip',name='± SD'))
    fig.add_trace(go.Scatter(x=f,y=arr[keep,15],line=dict(color='#91a7ae',dash='dot'),name='NS/Z'))
    fig.add_trace(go.Scatter(x=f,y=arr[keep,17],line=dict(color='#ad9e8c',dash='dot'),name='EW/Z'))
    fig.add_trace(go.Scatter(x=f,y=h,line=dict(color='#2677ab',width=2),name='Mean H/V',customdata=[[i,float(v),'pick'] for v in f]))
    ps=candidates(arr[keep],fmin,fmax)
    if show_detected and ps: fig.add_trace(go.Scatter(x=[p[0] for p in ps],y=[p[1] for p in ps],mode='markers',marker=dict(size=8,symbol='circle-open',color='#2677ab'),customdata=[[i,p[0],'pick'] for p in ps],name='Detected peaks'))
    d=r.ELEVATION-r.BedrockRaster_PredictedFt
    if show_guides:
        for value,color,label in [((d/a)**(1/b) if d>0 else np.nan,'#bc8b36','Draft raster depth → calculated Hz'),((r.DEPTH2BDRK/a)**(1/b) if r.DEPTH2BDRK>0 else np.nan,'#347e59','Well depth → calculated Hz')]:
            if np.isfinite(value) and fmin<=value<=fmax: fig.add_trace(go.Scatter(x=[value,value],y=[0,max(float(np.nanmax(h+sd)),1)],mode='lines',name=label,line=dict(color=color,dash='dash',width=1.4),hovertemplate=label+' %{x:.4f} Hz<extra></extra>'))
    for value,color,label,symbol in [(r.FIELD_FREQ,'#65717a','Database peak','circle-open'),(picks.get(i,np.nan),'#bd453c','Interpreted peak','diamond')]:
        if np.isfinite(value) and fmin<=value<=fmax and not (label=='Database peak' and np.isclose(value,picks.get(i,np.nan),atol=.00001,rtol=0)):
            amp=np.interp(value,f,h);fig.add_trace(go.Scatter(x=[value],y=[amp],mode='markers',name=label,marker=dict(color=color,symbol=symbol,size=11),customdata=[[i,float(value),'pick']],hovertemplate=label+' %{x:.4f} Hz<extra></extra>'))
    fig.update_xaxes(type='log',range=np.log10([fmin,fmax]),title='Frequency (Hz)');fig.update_yaxes(title='H/V amplitude',rangemode='tozero')
    return base(fig,height=305,legend=dict(orientation='h',y=-.23,font=dict(size=10)),clickmode='event')

CALIBRATION_TRACE_COLOR = "#a32487"
INACTIVE_CALIBRATION_TRACE_COLOR = "#d55e00"

def visible_section(section, hide=False):
    """Station rows included by cross-section quality filters, in display order."""
    if section.empty:return section.copy()
    section=section[~section.DATA_QUALITY.astype(str).str.strip().str.lower().str.startswith("bad")]
    if hide:section=section[section.DATA_QUALITY.map(eligible_quality)]
    return section.copy()

def validate_y_limits(mode, y_min=None, y_max=None):
    """Limits are entered in physical axis units, not log coordinates."""
    for value in (y_min, y_max):
        if value is not None:
            if not isinstance(value, (int, float)) or not np.isfinite(value):
                raise ValueError('Y-axis limits must be finite numbers or blank (Auto).')
            if mode == 'frequency' and value <= 0:
                raise ValueError('Frequency-axis limits must be greater than zero (Hz).')
    if y_min is not None and y_max is not None and y_min >= y_max:
        raise ValueError('Y min must be less than Y max, even in reversed depth mode.')


def apply_y_limits(fig, mode, values, y_min=None, y_max=None):
    validate_y_limits(mode, y_min, y_max)
    if mode == 'frequency':
        convert = np.log10
        default_lo, default_hi = -1., 2.
        min_pad = .015
    else:
        convert = float
        default_lo, default_hi = 0., 1000.
        min_pad = 2.
    if values:
        lo = convert(min(float(v.min()) for v in values))
        hi = convert(max(float(v.max()) for v in values))
        pad = max((hi-lo)*.025, min_pad)
        auto_lo, auto_hi = lo-pad, hi+pad
    else:
        auto_lo, auto_hi = default_lo, default_hi
        pad = max((auto_hi-auto_lo)*.025, min_pad)
        if y_min is None and y_max is None:
            return
    lo = auto_lo if y_min is None else convert(y_min)
    hi = auto_hi if y_max is None else convert(y_max)
    # A one-sided limit may lie outside the displayed data. Keep a small,
    # valid range in that case rather than silently reversing the axis.
    if lo >= hi:
        if y_min is None: lo = hi-pad
        elif y_max is None: hi = lo+pad
    bounds = [float(lo), float(hi)]
    fig.update_yaxes(range=bounds[::-1] if mode=='depth' else bounds, autorange=False)


def add_borehole_sticks(fig, logs, factor, mode, width=9, labels=False, legend=True):
    """Render the logged top/bottom intervals exactly at projected borehole x.

    A fixed screen-pixel width is independent of distance units and scale.
    Each segment has a middle vertex for hover and a NaN gap after it. No
    artificial interval is inserted for missing recovery or unlogged depths.
    """
    groups={}
    lx,ly,lt=[],[],[]
    width=float(np.clip(width,2,25))
    for well in logs:
        x=well['plot_x'] if 'plot_x' in well else well['distance_km']*factor
        elev=well['elev']
        if mode=='elevation' and not np.isfinite(elev):
            continue
        for interval in well['intervals']:
            top,bottom=interval['top'],interval['bottom']
            material=interval['lith']
            yt,yb=(elev-top,elev-bottom) if mode=='elevation' else (top,bottom)
            # Equal spacing associates the log with its station, rather than implying a distance.
            position_info = (f"Paired station: {escape(str(well['station_id']))} (schematic position)"
                             if 'station_id' in well else f"Offset from transect: {well['offset_km']:.3f} km")
            info=(f"<b>{escape(well['id'])}</b> · {escape(well.get('source', 'MGS'))} · {escape(well['county'])}<br>"
                  f"{escape(material)}<br>Formation: {escape(interval['formation'] or '—')}<br>"
                  f"Depth {top:g}–{bottom:g} ft · Thickness {bottom-top:g} ft<br>"
                  f"{position_info}<br>"
                  f"Elevation source: {escape(well['elev_source'])}"
                  + ('<br>QA: overlapping source intervals' if well.get('overlap') else ''))
            xs,ys,ts,cd=groups.setdefault(material,([],[],[],[]))
            xs.extend([x,x,x,None]);ys.extend([yt,(yt+yb)/2,yb,None]);ts.extend([info,info,info,None])
            target=[well['id'], well.get('key'), 'borehole']
            cd.extend([target,target,target,[None,None,None]])
        if labels:
            lx.append(x);ly.append(elev if mode=='elevation' else 0);lt.append(escape(well['id']))
    order={k:i for i,k in enumerate(LITH_COLORS)}
    for material,(xs,ys,ts,cd) in sorted(groups.items(),key=lambda item:(order.get(item[0],1000),item[0])):
        fig.add_trace(go.Scattergl(x=xs,y=ys,text=ts,customdata=cd,mode='lines',connectgaps=False,
            line=dict(color=LITH_COLORS.get(material,'#a3a3a3'),width=width),
            name=material,legendgroup='lith:'+material,showlegend=legend,
            hovertemplate='%{text}<extra>Lithology</extra>'))
    # Labels are rendered after other data layers, not underneath the surfaces.
    if lx:
        return go.Scattergl(x=lx,y=ly,text=lt,mode='text',textposition='top center',
            textfont=dict(size=10,color='#604521'),name='Borehole IDs',showlegend=False,
            hoverinfo='skip')
    return None


def cross_section(section,curves,picks,a,b,mode,fmin,fmax,width,hide,refs,spacing='distance',profile=None,show_candidates=False,continuous=False,labels=False,distance_units='mi',reference_width=.30,show_horizon=True,alignment="peak",active_calibration=None,y_min=None,y_max=None,
                  boreholes=None,borehole_width=9,borehole_labels=False,lithology_legend=True,
                  calibration_ids=None,section_revision=None,layer_flags=None,
                  geology_profile=None,station_geology=None):
    """Grouped traces reduce Plotly rendering overhead; all spectral samples remain pickable."""
    validate_y_limits(mode,y_min,y_max)
    fig=go.Figure();section=visible_section(section,hide);picks=picks or {};active_calibration=set(active_calibration or [])
    calibration_ids=set(calibration_ids or [])
    layers = set(layer_flags) if layer_flags is not None else (
        {'normal', 'active', 'inactive', 'baselines', 'database-peaks', 'interpreted-peaks', 'ties'}
        | ({'dem', 'draft', 'well'} if refs else set())
        | ({'candidates'} if show_candidates else set())
    )
    # Geographic logs retain their projected coordinates. Equal-spacing logs are
    # attached only to their corresponding visible calibration station.
    # Never convert actual lithologic intervals to hypothetical resonance frequencies.
    equal=not continuous or spacing=='equal'
    boreholes = [r for r in (boreholes or []) if mode=='depth' or np.isfinite(r['elev'])] if mode in ('elevation','depth') else []
    if equal:
        boreholes = [r for r in boreholes if r.get('station_id') in section.index]
    else:
        boreholes = [r for r in boreholes if 'distance_km' in r and 'station_id' not in r]
    if section.empty and not boreholes:
        fig.add_annotation(text='Draw a section or select stations in general transect mode.',showarrow=False)
        if mode=='frequency':fig.update_yaxes(type='log',title='Frequency (Hz)')
        elif mode=='depth':fig.update_yaxes(title='Calculated depth below station (ft)',autorange='reversed')
        else:fig.update_yaxes(title='Calculated elevation (ft)')
        apply_y_limits(fig,mode,[],y_min,y_max)
        return base(fig,height=505)
    factor=3280.839895 if distance_units=='ft' else 0.6213711922
    section['plot_x']=np.arange(len(section),dtype=float) if equal else section.distance_km*factor
    if not equal:section=section.sort_values('plot_x',kind='stable')
    if equal:
        # Fixed 0.30 station-spacing offset to the left of the HVSR baseline.
        # Copy dictionaries so cached geographic/paired log data are not mutated.
        boreholes = [dict(r, plot_x=float(section.loc[r['station_id'], 'plot_x']) - .30) for r in boreholes]
    distinct=np.unique(section.plot_x[np.isfinite(section.plot_x)]);gaps=np.diff(distinct);gaps=gaps[gaps>1e-6]
    typical_gap=float(np.median(gaps)) if len(gaps) else (1. if equal else factor)
    scale=width*typical_gap;bar=reference_width*typical_gap
    def z(f,r):return f if mode=='frequency' else a*f**b if mode=='depth' else r.ELEVATION-a*f**b
    def reference(depth,r):return (depth/a)**(1/b) if mode=='frequency' and depth>0 else depth if mode=='depth' else r.ELEVATION-depth if mode=='elevation' else np.nan
    def line_trace(x,y,name,color,dash='solid',outlined=True,**kw):
        trace = go.Scattergl(x=x,y=y,mode='lines',name=name,line=dict(color=color,width=2.4,dash=dash),**kw)
        if outlined:
            _add_outlined_surfaces(fig, [trace])
        else:
            fig.add_trace(trace)
    # Draw lithology first; all data lines use WebGL so their order is explicit.
    bh_labels = add_borehole_sticks(fig, boreholes, factor, mode, borehole_width,
                                   borehole_labels, lithology_legend) if boreholes else None
    horizon_enabled=continuous and not equal and show_horizon and mode in ('elevation','depth')
    horizon=[];ties_x=[];ties_y=[]
    # Each group is one trace, with None separators preventing connections between stations.
    bx=[];by=[];trace_groups={k:([],[],[],[]) for k in ('normal','inactive','active')};bars={};markers={}
    def markerbar(s,y,name,color,dash,i,depth,f,h,anchor=1,outlined=True):
        if not np.isfinite(y):return
        left=s-bar;right=s+bar
        # Always include the trace's horizontal deflection at the reference depth, when in band.
        if depth>0 and len(f):
            rf=(depth/a)**(1/b)
            if f[0]<=rf<=f[-1]:
                hit=s+scale*(float(np.interp(rf,f,h))-anchor);pad=.025*typical_gap
                left=min(left,hit-pad);right=max(right,hit+pad)
        g=bars.setdefault((name,color,dash,outlined),([],[],[]));g[0].extend([left,right,None]);g[1].extend([y,y,None]);g[2].extend([i,i,None])
    def peak(i,freq,x,y,name,color,symbol,size):
        g=markers.setdefault((name,color,symbol,size),([],[],[]));g[0].append(x);g[1].append(y);g[2].append([i,float(freq),'pick'])
    for i,r in section.iterrows():
        s=float(r.plot_x);arr=curves.get(i);f=np.array([]);h=np.array([]);anchor=1.;contact=None
        selected=picks.get(i,r.FIELD_FREQ)
        if arr is not None:
            band=arr[spectral_mask(arr,fmin,fmax)];f,h=band[:,:2].T
            if len(f):
                # Insert exact selected/database frequencies into the plotted polyline.
                # This avoids a small mismatch from nonlinear depth conversion between bins.
                additions=[q for q in (selected,r.FIELD_FREQ) if np.isfinite(q) and f[0]<=q<=f[-1]]
                if additions:
                    ff=np.unique(np.r_[f,additions]);h=np.interp(ff,f,h);f=ff
                valid_pick=np.isfinite(selected) and f[0]<=selected<=f[-1]
                if alignment=='peak' and valid_pick:anchor=float(np.interp(selected,f,h))
                y=z(f,r);x=s+scale*(h-anchor)
                if np.isfinite(y).any():
                    category='active' if i in active_calibration else 'inactive' if i in calibration_ids else 'normal'
                    if 'baselines' in layers:
                        bx.extend([s,s,None]);by.extend([float(np.nanmin(y)),float(np.nanmax(y)),None])
                    if category in layers:
                        xx,yy,cd,amps=trace_groups[category]
                        xx.extend(x.tolist()+[None]);yy.extend(np.asarray(y).tolist()+[None]);cd.extend([[i,float(v),'pick'] for v in f]+[[None,None,None]]);amps.extend(h.tolist()+[None])
                if 'candidates' in layers:
                    for pf,ph,_ in candidates(band,float(f[0]),float(f[-1])):
                        if valid_pick and np.isclose(pf,selected,rtol=0,atol=1e-9):continue
                        peak(i,pf,s+scale*(ph-anchor),z(pf,r),'Detected peaks','#2677ab','circle-open',5)
                if valid_pick and np.isfinite(z(selected,r)):
                    xp=s+scale*(float(np.interp(selected,f,h))-anchor);yp=float(z(selected,r))
                    contact=(s,yp,i,float(selected))
                    if horizon_enabled and 'ties' in layers and alignment!='peak' and not np.isclose(xp,s):
                        ties_x.extend([s,xp,None]);ties_y.extend([yp,yp,None])
                for freq,color,symbol,name in [(r.FIELD_FREQ,'#65717a','circle-open','Database peak'),(picks.get(i,np.nan),'#b9483b','diamond','Interpreted peak')]:
                    if ('database-peaks' if name=='Database peak' else 'interpreted-peaks') not in layers:
                        continue
                    if np.isfinite(freq) and f[0]<=freq<=f[-1] and not (name=='Database peak' and 'interpreted-peaks' in layers and np.isclose(freq,picks.get(i,np.nan),rtol=0,atol=.00001)):
                        active=valid_pick and np.isclose(freq,selected,rtol=0,atol=1e-9)
                        if active and horizon_enabled:color='#c03e3a';symbol='circle' if name=='Database peak' else 'diamond';name+=' (selected)'
                        peak(i,freq,s+scale*(np.interp(freq,f,h)-anchor),z(freq,r),name,color,symbol,9)
        if horizon_enabled:horizon.append(contact)
        if equal:
            ginfo = (station_geology or {}).get(i, {})
            surf_unit, surf_label, surf_color = _safe_geo(ginfo.get('surficial_unit'), ginfo.get('surficial_label'), ginfo.get('surficial_color'))
            bed_unit, bed_label, bed_color = _safe_geo(ginfo.get('bedrock_unit'), ginfo.get('bedrock_label'), ginfo.get('bedrock_color'))
            if 'dem' in layers and mode=='elevation':
                markerbar(s,r.ELEVATION,f'DEM / surficial geology — {surf_label}',surf_color,'solid',i,0,f,h,anchor)
            elif 'dem' in layers and mode=='depth':
                markerbar(s,0,f'Ground surface — {surf_label}',surf_color,'solid',i,0,f,h,anchor)

            d=r.ELEVATION-r.BedrockRaster_PredictedFt
            if 'draft' in layers and d>0:
                markerbar(
                    s,
                    reference(d,r),
                    ('Draft bedrock — ' + bed_label) if mode!='frequency' else ('Draft raster depth → calculated Hz — ' + bed_label),
                    bed_color,
                    'dash',
                    i,
                    d,
                    f,
                    h,
                    anchor,
                )

        if equal:
            # Under equal spacing, do not connect an interpreted horizon between stations,
            # but still show the station-level calculated/interpreted bedrock as a flat
            # reference bar when that overlay is enabled. This preserves the meaning of
            # equal-spacing mode while making the calculated bedrock position easy to review.
            if show_horizon and mode in ('elevation','depth') and np.isfinite(selected) and selected>0:
                interpreted_depth=float(a*selected**b)
                if interpreted_depth>0:
                    ginfo = (station_geology or {}).get(i, {})
                    _, bed_label, bed_color = _safe_geo(ginfo.get('bedrock_unit'), ginfo.get('bedrock_label'), ginfo.get('bedrock_color'))
                    markerbar(
                        s,
                        reference(interpreted_depth,r),
                        'HVSR interpreted bedrock — ' + bed_label,
                        bed_color,
                        'solid',
                        i,
                        interpreted_depth,
                        f,
                        h,
                        anchor,
                    )
        if 'well' in layers:
            if r.DEPTH2BDRK>0:markerbar(s,reference(r.DEPTH2BDRK,r),'Well depth (elevation approximate)' if mode!='frequency' else 'Well depth → calculated Hz','#7555a4','dot',i,r.DEPTH2BDRK,f,h,anchor,outlined=False)
    if bx and 'baselines' in layers:fig.add_trace(go.Scattergl(x=bx,y=by,mode='lines',line=dict(color='#c9d4db',width=1),name='Station baselines',showlegend=False,hoverinfo='skip',connectgaps=False))
    styles={
        'normal': ('#2677ab','Mean H/V trace',1.6),
        'inactive': (INACTIVE_CALIBRATION_TRACE_COLOR,'H/V — calibration well (not in live fit)',2.1),
        'active': (CALIBRATION_TRACE_COLOR,'H/V — used in live calibration',2.1),
    }
    for category,(xx,yy,cd,amps) in trace_groups.items():
        if not xx or category not in layers:
            continue
        color,name,weight=styles[category]
        fig.add_trace(go.Scattergl(x=np.asarray(xx,dtype=float),y=np.asarray(yy,dtype=float),mode='lines',
            line=dict(color=color,width=weight),name=name,customdata=cd,text=np.asarray(amps,dtype=float),
            hovertemplate='%{customdata[0]}<br>f=%{customdata[1]:.3f} Hz<br>H/V=%{text:.2f}<br>vertical=%{y:.1f}<extra></extra>',connectgaps=False))
    prof=profile if continuous and not equal else None
    if prof:
        x=np.asarray(prof['distance_km'])*factor;dem=prof.get('surface');bed=prof.get('bedrock');drift=prof.get('drift')
        gp = geology_profile or {}
        if mode=='elevation':
            if 'dem' in layers and dem is not None:
                if gp.get('surficial_labels') and gp.get('surficial_colors'):
                    _add_categorical_line(fig, x, dem, gp.get('surficial_labels'), gp.get('surficial_colors'), 'DEM / surficial geology')
                else:
                    line_trace(x,dem,'DEM raster profile','#347e59')
            if 'draft' in layers and bed is not None:
                if gp.get('bedrock_labels') and gp.get('bedrock_colors'):
                    _add_categorical_line(fig, x, bed, gp.get('bedrock_labels'), gp.get('bedrock_colors'), 'Draft bedrock geology', dash='dash')
                else:
                    line_trace(x,bed,'Draft bedrock raster profile','#c18a36','dash')
        else:
            d=dem-bed if dem is not None and bed is not None else drift
            if 'draft' in layers and d is not None:
                d=np.where(d>0,d,np.nan)
                if gp.get('bedrock_labels') and gp.get('bedrock_colors'):
                    _add_categorical_line(fig, x, d if mode=='depth' else (d/a)**(1/b), gp.get('bedrock_labels'), gp.get('bedrock_colors'), 'Draft bedrock geology' if mode=='depth' else 'Draft bedrock geology → calculated Hz', dash='dash')
                else:
                    line_trace(x,d if mode=='depth' else (d/a)**(1/b),'Draft raster depth' if mode=='depth' else 'Draft raster depth → calculated Hz','#c18a36','dash')
            if 'dem' in layers and mode=='depth' and dem is not None:
                if gp.get('surficial_labels') and gp.get('surficial_colors'):
                    _add_categorical_line(fig, x, np.where(np.isfinite(dem),0,np.nan), gp.get('surficial_labels'), gp.get('surficial_colors'), 'Ground surface', dash='solid')
                else:
                    line_trace(x,np.where(np.isfinite(dem),0,np.nan),'Ground surface (zero depth)','#347e59')
    # Geographic raster profiles and workbook station reference values are independent.
    # Plot the latter at the station BASELINE, not the deflected end of the spectrum.
    # Hover exposes both exact native raster samples, making stale input rasters or
    # off-line offsets diagnosable without altering the spectrum or interpretation.
    if continuous and not equal and mode == 'elevation':
        samples = (prof or {}).get('station_samples', {})
        def feet_text(value):
            return f'{value:,.2f} ft' if np.isfinite(value) else 'unavailable'
        for flag, kind, column, name, color in (
            ('dem', 'surface', 'ELEVATION', 'Workbook DEM at station', '#347e59'),
            ('draft', 'bedrock', 'BedrockRaster_PredictedFt', 'Workbook draft bedrock at station', '#c18a36'),
        ):
            if flag not in layers:
                continue
            xs, ys, ids, hover = [], [], [], []
            for i, r in section.iterrows():
                stored = r[column]
                if not np.isfinite(stored):
                    continue
                q = samples.get(i, {})
                actual = q.get('station', {}).get(kind, np.nan)
                center = q.get('centerline', {}).get(kind, np.nan)
                offset = float(r.offset_km) * 1000. / .3048
                xs.append(float(r.plot_x)); ys.append(float(stored)); ids.append([i, None, 'locate'])
                hover.append(f'{escape(str(i))}<br>{name}: {feet_text(stored)}'
                             f'<br>Loaded raster at station: {feet_text(actual)}'
                             f'<br>Loaded raster on centerline: {feet_text(center)}'
                             f'<br>Loaded − workbook: {feet_text(actual - stored)}'
                             f'<br>Station offset: {feet_text(offset)}')
            if xs:
                fig.add_trace(go.Scattergl(x=xs, y=ys, mode='markers', name=name,
                    marker=dict(color=color, size=8, symbol='square-open', line=dict(width=1.5)),
                    customdata=ids, text=hover, hovertemplate='%{text}<extra></extra>'))
    surface_bars = []
    for (name,color,dash,outlined),(xs,ys,ids) in bars.items():
        trace = go.Scattergl(x=xs,y=ys,mode='lines',line=dict(color=color,width=2.4,dash=dash),name=name,text=ids,customdata=[[i,None,'locate'] if i is not None else [None,None,None] for i in ids],hovertemplate='%{text}<br>'+name+'<br>%{y:.2f}<extra></extra>',connectgaps=False)
        if outlined:
            surface_bars.append(trace)
        else:
            fig.add_trace(trace)
    _add_outlined_surfaces(fig, surface_bars)
    if horizon_enabled and any(p is not None for p in horizon):
        # Retain a break at an included station without a valid displayed pick.
        hx=[p[0] if p else None for p in horizon];hy=[p[1] if p else None for p in horizon]
        if any(p is not None and q is not None for p,q in zip(horizon,horizon[1:])):
            if station_geology:
                _add_horizon_by_unit(fig, horizon, station_geology, prefix='HVSR interpreted bedrock')
            else:
                line_trace(hx,hy,'HVSR interpreted bedrock','#c03e3a',connectgaps=False,customdata=[[p[2],p[3],'locate'] if p else [None,None,None] for p in horizon],hovertemplate='%{customdata[0]}<br>Selected peak %{customdata[1]:.4f} Hz<br>Calculated %{y:.1f} ft<extra>HVSR interpretation</extra>')
        if ties_x:line_trace(ties_x,ties_y,'Peak-to-station guide','#c03e3a','dot',outlined=False,showlegend=False,hoverinfo='skip',connectgaps=False)
    for (name,color,symbol,size),(xs,ys,cs) in markers.items():fig.add_trace(go.Scattergl(x=xs,y=ys,mode='markers',marker=dict(color=color,symbol=symbol,size=size),name=name,customdata=cs,hovertemplate='%{customdata[0]}<br>'+name+' %{customdata[1]:.3f} Hz<extra></extra>'))
    if bh_labels is not None:
        fig.add_trace(bh_labels)
    title='Station order — equal spacing, not distance' if equal else f'Distance along drawn transect ({distance_units}) — trace deflection is amplitude'
    # Numeric distance ticks are independent of the optional station labels.
    if equal:
        fig.update_xaxes(showticklabels=False,title=title)
        if len(section)>25:
            fig.update_xaxes(range=[-1,25])
    else:fig.update_xaxes(title=title,tickmode='auto',tickformat=',.0f' if distance_units=='ft' else '.2f')
    if labels:
        groups={}
        for i,r in section.iterrows():groups.setdefault(float(r.plot_x),[]).append(i)
        for x,ids in groups.items():
            fig.add_annotation(x=x,y=0,xref='x',yref='paper',text='<br>'.join(ids),showarrow=False,textangle=-60,yshift=-49,yanchor='top',xanchor='right',font=dict(size=10,color='#435b6b'))
    # Fit the actual visible plot values, including the full converted spectrum, rather than arbitrary frequency bounds or zero.
    values=[]
    for trace in fig.data:
        if trace.y is None or trace.visible in (False,'legendonly'):continue
        v=np.asarray(trace.y,dtype=float);v=v[np.isfinite(v)]
        if mode=='frequency':v=v[v>0]
        if v.size:values.append(v)
    if mode=='frequency':fig.update_yaxes(type='log',title='Frequency (Hz)')
    elif mode=='depth':fig.update_yaxes(title='Calculated depth below station (ft)',autorange='reversed')
    else:fig.update_yaxes(title='Calculated elevation (ft)')
    apply_y_limits(fig,mode,values,y_min,y_max)
    revision=sha1(repr(section_revision if section_revision is not None else tuple(section.index)).encode()).hexdigest()[:16]
    # Plotly manages a single fixed-size responsive canvas. All stations and
    # original frequencies remain present; no lossy spectral thinning is applied.
    # Reserve legend space when logs add many additional entries.
    show_legend = 'legend' in layers if layer_flags is not None else True
    extra_legend = show_legend and boreholes and lithology_legend
    fig=base(fig,height=(565 if labels else 505)+(95 if extra_legend else 0),
        legend=dict(orientation='h',y=1.02,yanchor='bottom',font=dict(size=10)),
        clickmode='event',dragmode='pan',autosize=True,showlegend=show_legend,
        uirevision=f'full-spectrum-{revision}-{mode}-{equal}-{distance_units}-{labels}-{alignment}-{y_min}-{y_max}')
    fig.update_layout(margin=dict(l=58,r=18,t=145 if extra_legend else 68 if show_legend else 18,b=160 if labels else 62))
    return fig
