/* Leaflet map, local Dash state bridge. Vertices are [longitude, latitude]. */
window.dash_clientside = Object.assign({}, window.dash_clientside, {hvsr: {map: function(payload) {
 if (!payload) return window.dash_clientside.no_update;
 const el=document.getElementById('leaflet-map'); if(!el || !window.L) return 'Map library unavailable; check internet connection and reload.';
 let s=el._hvsr;
 if(!s){
  const map=L.map(el,{preferCanvas:true}).setView([43.3,-85.1],9);map.createPane('rasterPane');map.getPane('rasterPane').style.zIndex=350;
  const osm=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{attribution:'© OpenStreetMap contributors',maxZoom:19});
  const imagery=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{attribution:'Esri, Maxar, Earthstar Geographics and GIS User Community',maxZoom:19});
  const labels=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',{attribution:'Esri reference labels',pane:'overlayPane',maxZoom:19});
  const topo=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}',{attribution:'Esri and contributors',maxZoom:19});
  const hybrid=L.layerGroup([imagery,labels]);topo.addTo(map);
  const basemaps={'Topographic':topo,'Imagery / hybrid':hybrid,'OpenStreetMap':osm};
  L.control.scale({imperial:true,metric:true}).addTo(map);
  const group=L.layerGroup().addTo(map), lineGroup=L.layerGroup().addTo(map), sketch=L.polyline([],{color:'#e33e38',weight:3,dashArray:'6 4'}).addTo(map);
  s=el._hvsr={map,basemaps,group,lineGroup,sketch,vertices:[],drawing:false,free:false,dragging:false,points:[],overlays:{},rev:null,activeRaster:"none",activeBase:"Topographic"};
  const coord=L.control({position:'bottomleft'});coord.onAdd=()=>{let d=L.DomUtil.create('div','map-coordinate');d.textContent='Longitude / latitude (°)';s.coord=d;return d;};coord.addTo(map);
  const set=(id,data)=>window.dash_clientside.set_props(id,{data});
  function snap(ll){let best=15,result=ll;const p=map.latLngToContainerPoint(ll);for(const st of s.points){const q=L.latLng(st.lat,st.lon),d=p.distanceTo(map.latLngToContainerPoint(q));if(d<best){best=d;result=q;}}return result;}
  function add(ll){ll=snap(ll);const v=[ll.lng,ll.lat];const last=s.vertices.at(-1);if(!last||last[0]!==v[0]||last[1]!==v[1])s.vertices.push(v);sketch.setLatLngs(s.vertices.map(p=>[p[1],p[0]]));}
  function start(free){s.drawing=true;s.free=free;s.vertices=[];sketch.setLatLngs([]);map.getContainer().style.cursor='crosshair';s.msg.textContent=free?'Drag to sketch, then Finish.':'Click vertices or stations, then Finish.';map.doubleClickZoom.disable();if(free)map.dragging.disable();}
  function end(commit){if(commit&&s.vertices.length<2){s.msg.textContent='Add at least two distinct vertices before finishing.';return;}if(commit)set('path',s.vertices.slice());s.drawing=false;s.dragging=false;s.free=false;s.vertices=[];sketch.setLatLngs([]);map.dragging.enable();map.doubleClickZoom.enable();map.getContainer().style.cursor='';s.msg.textContent='Draw a line or click a station to inspect.';}
  const box=document.getElementById('draw-toolbar');box.replaceChildren();box.className='draw-toolbar';for(const [name,fn] of [['Draw vertices',()=>start(false)],['Freehand',()=>start(true)],['Undo vertex',()=>{s.vertices.pop();sketch.setLatLngs(s.vertices.map(p=>[p[1],p[0]]));}],['Finish',()=>end(true)],['Cancel',()=>end(false)],['Clear section',()=>{end(false);set('path',[]);} ]]){const b=L.DomUtil.create('button','',box);b.type='button';b.textContent=name;L.DomEvent.on(b,'click',fn);}s.msg=L.DomUtil.create('div','draw-msg',box);s.msg.textContent='Draw a line or click a station to inspect.';
  map.on('click',e=>{if(s.drawing&&!s.free)add(e.latlng);});
  map.on('mousedown',e=>{if(s.drawing&&s.free){s.dragging=true;add(e.latlng);s.last=e.containerPoint;}});
  map.on('mousemove',e=>{s.coord.textContent=`${e.latlng.lng.toFixed(6)}°, ${e.latlng.lat.toFixed(6)}°`;if(s.dragging&&e.containerPoint.distanceTo(s.last)>9){add(e.latlng);s.last=e.containerPoint;}});
  map.on('mouseup',e=>{if(s.dragging){add(e.latlng);s.dragging=false;}});document.addEventListener('mouseup',()=>{s.dragging=false;});
  s.updateLegend=()=>{const el=document.getElementById('raster-legend');if(!el)return;el.replaceChildren();for(const o of Object.values(s.overlays)){if(!map.hasLayer(o.layer))continue;const r=o.meta;const item=document.createElement('div');item.className='raster-key';const label=document.createElement('strong');label.textContent=r.label+' ('+r.units+')';const ramp=document.createElement('div');ramp.className='raster-ramp';ramp.style.background='linear-gradient(to right,'+r.colors.map(c=>'rgb('+c.join(',')+')').join(',')+')';const range=document.createElement('div');range.className='raster-range';for(const v of Array.from({length:5},(_,i)=>r.range[0]+(r.range[1]-r.range[0])*i/4)){const t=document.createElement('span');t.textContent=v.toFixed(1);range.append(t);}item.append(label,ramp,range);const note=document.createElement('small');note.textContent='2–98% display stretch · low/high end colors include clipped extremes · valid cells opaque.';item.append(note);el.append(item);}};
  s.stationClick=(st,e)=>{if(s.drawing){if(!s.free)add(L.latLng(st.lat,st.lon));}else set('map-click',{id:st.id,t:Date.now()});};
 }
 s.points=payload.stations||[];s.group.clearLayers();s.lineGroup.clearLayers();
 const chosen=new Set(payload.selected||[]);for(const st of s.points){const m=L.circleMarker([st.lat,st.lon],{radius:chosen.has(st.id)?7:5,color:chosen.has(st.id)?'#f59e0b':'#fff',weight:chosen.has(st.id)?3:1,fillColor:st.loaded?'#157b9e':'#84939f',fillOpacity:.95,bubblingMouseEvents:false});const tip=document.createElement('span');tip.textContent=`${st.id} | ${st.quality} | ${st.lat.toFixed(5)}, ${st.lon.toFixed(5)}`;m.bindTooltip(tip);m.on('click',e=>s.stationClick(st,e));m.addTo(s.group);}
 if(payload.corridor)L.geoJSON(payload.corridor,{interactive:false,style:{color:'#e69b38',weight:1,fillOpacity:.15}}).addTo(s.lineGroup);
 if(payload.path?.length>1)L.polyline(payload.path.map(p=>[p[1],p[0]]),{color:'#d5443e',weight:3,interactive:false}).addTo(s.lineGroup);
 if(s.rev!==payload.revision&&s.points.length){s.map.fitBounds(s.points.map(p=>[p.lat,p.lon]),{padding:[35,35]});s.rev=payload.revision;}
 const layers=payload.rasters||{};for(const [key,old] of Object.entries(s.overlays)){if(!layers[key]||layers[key].url!==old.url){s.map.removeLayer(old.layer);delete s.overlays[key];}}
 for(const [key,r] of Object.entries(layers)){if(!s.overlays[key]){const layer=L.imageOverlay(r.url,r.bounds,{opacity:1,interactive:false,pane:'rasterPane'});s.overlays[key]={layer,url:r.url,meta:r};}}
 // Layer controls outside the map. Only one opaque raster is visible at once.
 const toolbar=document.getElementById('map-layer-toolbar');
 function syncRaster(){for(const [key,o] of Object.entries(s.overlays)){if(key===s.activeRaster){if(!s.map.hasLayer(o.layer))o.layer.addTo(s.map);}else if(s.map.hasLayer(o.layer))s.map.removeLayer(o.layer);}s.updateLegend();}
 if(toolbar){
  if(!s.overlays[s.activeRaster])s.activeRaster='none';
  toolbar.replaceChildren();
  const makeSelect=(title,entries,value,change)=>{const label=document.createElement('label');label.textContent=title;const sel=document.createElement('select');for(const [key,name] of entries){const o=document.createElement('option');o.value=key;o.textContent=name;sel.append(o);}sel.value=value;sel.addEventListener('change',()=>change(sel.value));label.append(sel);toolbar.append(label);};
  makeSelect('Basemap',Object.keys(s.basemaps).map(k=>[k,k]),s.activeBase,key=>{s.map.removeLayer(s.basemaps[s.activeBase]);s.activeBase=key;s.basemaps[key].addTo(s.map);});
  makeSelect('Raster layer',[['none','None'],...Object.entries(s.overlays).map(([k,o])=>[k,o.meta.label])],s.activeRaster,key=>{s.activeRaster=key;syncRaster();});
 }
 syncRaster();s.group.eachLayer(m=>m.bringToFront());s.map.invalidateSize();return '';
}}});
