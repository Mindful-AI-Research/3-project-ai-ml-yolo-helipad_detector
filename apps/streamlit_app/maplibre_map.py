"""maplibre_map.py — one map engine for the whole dashboard (globe -> street level).

Why this module exists
----------------------
The maps used to be Folium/Leaflet (flat) with a separate three.js globe drawn on top as an
intro. Two engines meant two looks and an intro that "appeared and vanished". MapLibre GL has a
real globe projection, so the SAME map starts as a planet and dives into the final view: one
engine, one art. The idea follows the OSIRIS project (MIT, (c) 2026 simplifaisoul), which also
builds on MapLibre GL's globe; no OSIRIS code is copied here (see THIRD_PARTY_NOTICES.md).

Usage
-----
    html = render_map_html(spec)          # spec: plain dict, see `_DEFAULTS` and the docstring below
    st.iframe(html, height=520)           # or the app's `_html_iframe`

spec keys (all optional except `center`)
    id            unique key per map (keeps the once-per-session intro flag apart)
    lang          "pt" | "en"  (labels, part of the intro flag)
    center        [lat, lon]   final view
    zoom          final zoom
    fit           [[lat, lon], [lat, lon]]  final view from bounds (overrides center/zoom)
    base          "dark" | "light" | "satellite"
    markers       [{lat, lon, html, anchor, tip, tip_bg, tip_fg, popup}]   DOM markers
    lines         [{coords: [[lat, lon], ...], color, width, opacity, dash}]
    heat          {points: [[lat, lon], ...], radius, stops: [[0.2, "#..."], ...]}
    legend        {title, gradient, low, high, note}
    intro         {target: [lat, lon], label, caption, skip, replay, ms}   globe -> map dive
    regions       [{name, lat, lon}]  for the helicopter-landing flourish at close zoom
    heli          {paused: bool}
    labels        {dark, light, satellite}
"""
from __future__ import annotations

import json

MAPLIBRE_VERSION = "5.6.0"

_DEFAULTS = {
    "id": "map",
    "lang": "pt",
    "zoom": 5,
    "base": "dark",
    "markers": [],
    "lines": [],
    "heat": None,
    "legend": None,
    "intro": None,
    "regions": [],
    "heli": {"paused": False},
    "labels": {"vector": "Teal", "dark": "Dark", "light": "Light", "satellite": "Satellite"},
}


def render_map_html(spec: dict) -> str:
    """Self-contained HTML document with the map. Everything user-facing is escaped through JSON."""
    full = {**_DEFAULTS, **spec}
    payload = json.dumps(full, ensure_ascii=False).replace("</", "<\\/")
    return _TEMPLATE.replace("__SPEC__", payload).replace("__VER__", MAPLIBRE_VERSION)


_TEMPLATE = r"""<!doctype html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/maplibre-gl@__VER__/dist/maplibre-gl.css">
<style>
  html,body{margin:0;height:100%;background:#05080b;overflow:hidden;font:12px/1.4 system-ui,-apple-system,Segoe UI,sans-serif}
  #wrap{position:absolute;inset:0;border-radius:12px;overflow:hidden;background:#05080b}
  #stars{position:absolute;inset:0;pointer-events:none}
  .st{position:absolute;border-radius:50%;background:#8D9BAA;animation:tw ease-in-out infinite}
  @keyframes tw{0%,100%{opacity:.12}50%{opacity:.7}}
  #map{position:absolute;inset:0}
  .maplibregl-canvas{outline:none}
  /* glass UI */
  .glass{background:rgba(8,14,20,.82);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);
    border:1px solid rgba(255,255,255,.12);border-radius:12px;box-shadow:0 8px 24px rgba(0,0,0,.35);color:#E3EAF1}
  #legend{position:absolute;left:10px;bottom:26px;padding:10px 14px;min-width:170px;z-index:5}
  #legend b{display:block;font-size:10.5px;letter-spacing:.14em;text-transform:uppercase;color:#8FD3CB;margin-bottom:7px;font-weight:600}
  #legend .bar{height:8px;border-radius:6px;margin:2px 0 5px}
  #legend .row{display:flex;justify-content:space-between;color:#B7C7D3;font-size:11px}
  #legend .note{color:#8A97A6;font-size:10.5px;margin-top:6px}
  #bases{position:absolute;left:10px;top:10px;display:flex;gap:2px;padding:3px;z-index:5}
  #bases button,#replay{background:none;border:0;color:#B7C7D3;font:600 11px system-ui;padding:5px 10px;border-radius:9px;cursor:pointer}
  #bases button.on{background:linear-gradient(135deg,rgba(20,184,166,.85),rgba(14,117,109,.9));color:#fff}
  #bases button:hover:not(.on),#replay:hover{color:#fff;background:rgba(255,255,255,.08)}
  #replay{position:absolute;right:10px;bottom:26px;z-index:5;padding:6px 11px;display:none}
  #tip{position:absolute;pointer-events:none;z-index:9;display:none;padding:4px 8px;border-radius:5px;font-weight:600;
    box-shadow:0 1px 6px rgba(0,0,0,.45);white-space:nowrap;font-size:12px;transform:translate(12px,-34px)}
  /* intro HUD */
  #hud{position:absolute;left:0;right:0;top:14px;text-align:center;pointer-events:none;z-index:6;opacity:0;transition:opacity .8s}
  #hud .k{font-size:10px;letter-spacing:.24em;color:#14b8a6;margin-bottom:4px}
  #hud .t{font:700 clamp(18px,3.2vw,28px) Georgia,serif;color:#fff;text-shadow:0 2px 12px rgba(0,0,0,.7)}
  #hud .s{font-size:10px;letter-spacing:.16em;color:rgba(255,255,255,.6);margin-top:2px}
  #hud .c{font-size:10px;letter-spacing:.16em;text-transform:uppercase;color:#14b8a6;margin-top:6px;opacity:.9}
  #skip{position:absolute;right:10px;top:10px;z-index:7;padding:6px 12px;color:#E3EAF1;font:600 11px system-ui;cursor:pointer;display:none}
  #bar{position:absolute;left:0;bottom:0;height:2px;width:0;background:linear-gradient(90deg,#14b8a6,#dd0000);z-index:7}
  /* markers */
  .hd-mk{cursor:pointer}
  .hd-pin{width:26px;height:26px;border-radius:50% 50% 50% 0;transform:rotate(-45deg);border:2px solid #fff;
    box-shadow:0 2px 6px rgba(0,0,0,.55);display:flex;align-items:center;justify-content:center}
  .hd-pin span{transform:rotate(45deg);font-size:13px;line-height:1}
  .maplibregl-popup-content{background:rgba(8,14,20,.94);color:#E3EAF1;border:1px solid rgba(20,184,166,.45);border-radius:12px;padding:10px 12px;font:12px/1.45 system-ui;box-shadow:0 8px 24px rgba(0,0,0,.5)}
  .maplibregl-popup-content b{color:#fff}
  .maplibregl-popup-close-button{color:#8FD3CB;background:none;border:0;outline:none;border-radius:0 10px 0 6px}
  .maplibregl-popup-close-button:hover{background:rgba(20,184,166,.2);color:#fff}
  .maplibregl-popup-anchor-top .maplibregl-popup-tip{border-bottom-color:rgba(8,14,20,.94)}
  .maplibregl-popup-anchor-bottom .maplibregl-popup-tip{border-top-color:rgba(8,14,20,.94)}
  .maplibregl-popup-anchor-left .maplibregl-popup-tip{border-right-color:rgba(8,14,20,.94)}
  .maplibregl-popup-anchor-right .maplibregl-popup-tip{border-left-color:rgba(8,14,20,.94)}
  .maplibregl-ctrl-group button:hover{background:rgba(20,184,166,.18)!important}
  .maplibregl-popup-close-button{font-size:16px;padding:2px 6px}
  .maplibregl-ctrl-group{background:rgba(8,14,20,.82)!important;border:1px solid rgba(255,255,255,.12);border-radius:10px!important;box-shadow:none!important}
  .maplibregl-ctrl-group button+button{border-top:1px solid rgba(255,255,255,.1)!important}
  .maplibregl-ctrl-group button .maplibregl-ctrl-icon{filter:invert(1) opacity(.85)}
  .maplibregl-ctrl-scale{background:rgba(8,14,20,.75)!important;color:#B7C7D3!important;border-color:#8A97A6!important;border-radius:0 0 6px 6px}
  .maplibregl-ctrl-attrib{background:rgba(8,14,20,.7)!important;color:#8A97A6!important}
  .maplibregl-ctrl-attrib a{color:#8FD3CB!important}
</style></head>
<body>
<div id="wrap">
  <div id="stars"></div>
  <div id="map"></div>
  <div id="bases" class="glass"></div>
  <div id="legend" class="glass" style="display:none"></div>
  <div id="hud"></div>
  <div id="skip" class="glass"></div>
  <div id="replay" class="glass"></div>
  <div id="tip"></div>
  <div id="bar"></div>
</div>
<script src="https://cdn.jsdelivr.net/npm/maplibre-gl@__VER__/dist/maplibre-gl.js"></script>
<script>
(function(){
"use strict";
var S = __SPEC__;
var $ = function(id){return document.getElementById(id);};
var dbg=function(m){if(S.debug){try{console.log('[hdmap:'+S.id+'] '+m);}catch(e){}}};

/* ---------- starfield (CSS only: keeps animating inside a 1px/hidden iframe) ---------- */
(function(){var h=$('stars'),i,e,r;function R(a,b){return a+Math.random()*(b-a);}
  for(i=0;i<130;i++){e=document.createElement('div');e.className='st';r=R(1,2.1);
    e.style.cssText='left:'+R(0,100).toFixed(2)+'%;top:'+R(0,100).toFixed(2)+'%;width:'+r.toFixed(1)+'px;height:'+r.toFixed(1)+'px;animation-duration:'+R(2.2,6).toFixed(2)+'s;animation-delay:-'+R(0,6).toFixed(2)+'s';h.appendChild(e);}
})();


/* ---------- level 2: our own vector basemap (OpenMapTiles schema via OpenFreeMap), recoloured to the project palette ---------- */
var VEC_URL='https://tiles.openfreemap.org/planet';
var VEC_GLYPHS='https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf';
var VEC_ATTR='&copy; <a href="https://openfreemap.org">OpenFreeMap</a> <a href="https://www.openmaptiles.org/">&copy; OpenMapTiles</a> Data from <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>';
function vectorLayers(lang){
  var C={land:'#06131a',water:'#04262c',waterLine:'#07343b',wood:'#08202a',grass:'#08202a',park:'#0a2b2d',res:'#08171e',ind:'#0a1b22',
    bld:'#0f2f3a',bldLine:'#1a4b56',aero:'#102a33',runway:'#1d4a55',
    motorway:'#1f8f86',trunk:'#1a7c76',primary:'#176a67',secondary:'#135a58',tertiary:'#104a4b',minor:'#0d3c40',service:'#0b3237',rail:'#2b5663',
    bnd2:'#46b3a7',bnd4:'#2f7773',txt:'#9fd8d0',txtDim:'#5aa9a0',halo:'#04101a',water_txt:'#2a8f95',red:'#dd0000'};
  var nm=lang==='pt'?['coalesce',['get','name:pt'],['get','name']]:['coalesce',['get','name_en'],['get','name:latin'],['get','name']];
  var F='Noto Sans Regular',FB='Noto Sans Bold',FI='Noto Sans Italic';
  var w=function(a,b,c){return ['interpolate',['exponential',1.4],['zoom'],a[0],a[1],b[0],b[1],c[0],c[1]];};
  var L=[];
  L.push({id:'v-land',type:'background',paint:{'background-color':C.land}});
  L.push({id:'v-landcover',type:'fill',source:'ofm','source-layer':'landcover',paint:{'fill-color':['match',['get','class'],['wood','forest'],C.wood,['grass','farmland'],C.grass,'ice','#12303a',C.grass],'fill-opacity':.9}});
  L.push({id:'v-landuse',type:'fill',source:'ofm','source-layer':'landuse',paint:{'fill-color':['match',['get','class'],['residential','suburb','neighbourhood'],C.res,['industrial','commercial','retail'],C.ind,['cemetery','hospital','school','university'],'#0a1f26',C.res],'fill-opacity':.85}});
  L.push({id:'v-park',type:'fill',source:'ofm','source-layer':'park',paint:{'fill-color':C.park,'fill-opacity':.75}});
  L.push({id:'v-water',type:'fill',source:'ofm','source-layer':'water',paint:{'fill-color':C.water}});
  L.push({id:'v-waterway',type:'line',source:'ofm','source-layer':'waterway',paint:{'line-color':C.waterLine,'line-width':w([8,.4],[12,1],[18,4])}});
  L.push({id:'v-aero',type:'fill',source:'ofm','source-layer':'aeroway',minzoom:10,filter:['==',['geometry-type'],'Polygon'],paint:{'fill-color':C.aero}});
  L.push({id:'v-runway',type:'line',source:'ofm','source-layer':'aeroway',minzoom:10,filter:['all',['==',['geometry-type'],'LineString'],['in',['get','class'],['literal',['runway','taxiway']]]],paint:{'line-color':C.runway,'line-width':w([10,1],[14,3],[18,12])}});
  L.push({id:'v-bld',type:'fill',source:'ofm','source-layer':'building',minzoom:13,paint:{'fill-color':C.bld,'fill-opacity':['interpolate',['linear'],['zoom'],13,0,15,.9],'fill-outline-color':C.bldLine}});
  var roads=[['motorway',C.motorway,[[5,.6],[10,1.6],[18,16]],0],['trunk',C.trunk,[[5,.5],[10,1.3],[18,14]],0],['primary',C.primary,[[6,.4],[10,1.1],[18,12]],5],
    ['secondary',C.secondary,[[8,.4],[12,1],[18,10]],8],['tertiary',C.tertiary,[[9,.4],[12,.9],[18,8]],9],['minor',C.minor,[[11,.3],[14,.8],[18,6]],11],['service',C.service,[[13,.3],[16,.8],[18,3]],13]];
  roads.forEach(function(r){
    var cls=r[0]==='minor'?['minor','road','street','street_limited','path','track']:r[0]==='tertiary'?['tertiary']:[r[0]];
    L.push({id:'v-road-'+r[0],type:'line',source:'ofm','source-layer':'transportation',minzoom:r[3],filter:['all',['in',['get','class'],['literal',cls]],['!=',['get','brunnel'],'tunnel']],
      layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':r[1],'line-width':w(r[2][0],r[2][1],r[2][2])}});
  });
  L.push({id:'v-rail',type:'line',source:'ofm','source-layer':'transportation',minzoom:10,filter:['==',['get','class'],'rail'],paint:{'line-color':C.rail,'line-width':.8,'line-dasharray':[3,3]}});
  L.push({id:'v-bnd2',type:'line',source:'ofm','source-layer':'boundary',filter:['==',['get','admin_level'],2],paint:{'line-color':C.bnd2,'line-width':w([1,.6],[6,1.2],[12,2]),'line-opacity':.85}});
  L.push({id:'v-bnd4',type:'line',source:'ofm','source-layer':'boundary',minzoom:3,filter:['==',['get','admin_level'],4],paint:{'line-color':C.bnd4,'line-width':.8,'line-dasharray':[4,3],'line-opacity':.8}});
  // the thing this project is about: helipads / heliports in OpenStreetMap, in project red
  L.push({id:'v-helipad-area',type:'fill',source:'ofm','source-layer':'aeroway',minzoom:11,filter:['all',['==',['geometry-type'],'Polygon'],['in',['get','class'],['literal',['helipad','heliport']]]],paint:{'fill-color':C.red,'fill-opacity':.55}});
  L.push({id:'v-helipad-pt',type:'circle',source:'ofm','source-layer':'aeroway',minzoom:10,filter:['all',['==',['geometry-type'],'Point'],['in',['get','class'],['literal',['helipad','heliport']]]],paint:{'circle-color':C.red,'circle-radius':w([10,2.5],[14,5],[18,9]),'circle-stroke-color':'#fff','circle-stroke-width':1,'circle-opacity':.9}});
  var tl=function(sz,col,font,extra){return Object.assign({'text-field':nm,'text-font':[font||F],'text-size':sz},extra||{});};
  var th=function(col,op){return {'text-color':col,'text-halo-color':C.halo,'text-halo-width':1.4,'text-opacity':op==null?1:op};};
  L.push({id:'v-water-name',type:'symbol',source:'ofm','source-layer':'water_name',minzoom:3,layout:tl(11,0,FI,{'text-letter-spacing':.1}),paint:th(C.water_txt,.9)});
  L.push({id:'v-road-name',type:'symbol',source:'ofm','source-layer':'transportation_name',minzoom:14,layout:tl(10,0,F,{'symbol-placement':'line','text-max-angle':30}),paint:th(C.txtDim,.9)});
  L.push({id:'v-place-suburb',type:'symbol',source:'ofm','source-layer':'place',minzoom:11,filter:['in',['get','class'],['literal',['suburb','neighbourhood','quarter','village','hamlet']]],layout:tl(['interpolate',['linear'],['zoom'],11,10,16,13],0,F,{'text-transform':'uppercase','text-letter-spacing':.06,'text-max-width':8}),paint:th(C.txtDim,.9)});
  L.push({id:'v-place-town',type:'symbol',source:'ofm','source-layer':'place',minzoom:8,filter:['==',['get','class'],'town'],layout:tl(['interpolate',['linear'],['zoom'],8,11,14,15],0,F),paint:th(C.txt)});
  L.push({id:'v-place-city',type:'symbol',source:'ofm','source-layer':'place',minzoom:4,filter:['==',['get','class'],'city'],layout:tl(['interpolate',['linear'],['zoom'],4,11,12,18],0,FB),paint:th('#d5f2ee')});
  L.push({id:'v-place-state',type:'symbol',source:'ofm','source-layer':'place',minzoom:3,maxzoom:8,filter:['==',['get','class'],'state'],layout:tl(10.5,0,F,{'text-transform':'uppercase','text-letter-spacing':.12}),paint:th(C.txtDim,.8)});
  L.push({id:'v-place-country',type:'symbol',source:'ofm','source-layer':'place',maxzoom:7,filter:['==',['get','class'],'country'],layout:tl(['interpolate',['linear'],['zoom'],1,10,6,16],0,FB,{'text-transform':'uppercase','text-letter-spacing':.14}),paint:th('#bfe9e3',.95)});
  return L;
}
var VEC_IDS=[];

/* ---------- basemaps ---------- */
var CARTO=function(k){return ['a','b','c','d'].map(function(s){return 'https://'+s+'.basemaps.cartocdn.com/'+k+'/{z}/{x}/{y}.png';});};
var BASES={
  vector:{},
  dark:{tiles:CARTO('dark_all'),max:20,attr:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>'},
  light:{tiles:CARTO('light_all'),max:20,attr:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>'},
  satellite:{tiles:['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'],max:19,
    attr:'Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community'}
};
var order=['vector','dark','light','satellite'];
/* Level-1 art direction: the raster basemaps are tinted to the project palette (deep teal on near-black).
   `tint` = colour laid over the basemap (under markers), `paint` = raster adjustments. */
var TINT={
  vector:{color:'#0e756d',opacity:0,paint:{}},
  dark:{color:'#0e756d',opacity:.20,paint:{'raster-saturation':-.35,'raster-contrast':.12,'raster-brightness-max':.92}},
  light:{color:'#14b8a6',opacity:.07,paint:{'raster-saturation':-.2,'raster-contrast':.04}},
  satellite:{color:'#04252a',opacity:.22,paint:{'raster-saturation':-.2,'raster-contrast':.1,'raster-brightness-max':.95}}
};
var style={version:8,projection:{type:'globe'},sources:{},layers:[{id:'bg',type:'background',paint:{'background-color':'#05080b'}}]};
style.glyphs=VEC_GLYPHS;
style.sources.ofm={type:'vector',url:VEC_URL,attribution:VEC_ATTR};
var initBase=(S.base==='dark'&&S.vector!==false)?'vector':S.base;
vectorLayers(S.lang).forEach(function(l){VEC_IDS.push(l.id);l.layout=Object.assign({visibility:initBase==='vector'?'visible':'none'},l.layout||{});style.layers.push(l);});
order.forEach(function(k){
  if(k==='vector')return;
  style.sources[k]={type:'raster',tiles:BASES[k].tiles,tileSize:256,maxzoom:BASES[k].max,attribution:BASES[k].attr};
  style.layers.push({id:'base-'+k,type:'raster',source:k,layout:{visibility:k===initBase?'visible':'none'},paint:Object.assign({'raster-fade-duration':200},TINT[k].paint)});
});

/* ---------- camera ---------- */
var map, finalCam={center:[S.center[1],S.center[0]],zoom:S.zoom};
var intro=S.intro, playedKey=S.id+'|'+S.lang, parentFlags;
try{parentFlags=window.parent.__hdMapIntro=window.parent.__hdMapIntro||{};}catch(e){parentFlags={};}
var alreadyPlayed=!!parentFlags[playedKey];
var playIntro=!!intro && !alreadyPlayed;
var startCam=playIntro?{center:[(intro.target[1]||0)+70,12],zoom:1.0}:finalCam;

map=new maplibregl.Map({container:'map',style:style,center:startCam.center,zoom:startCam.zoom,
  minZoom:1,maxZoom:19,attributionControl:{compact:true},dragRotate:true,pitchWithRotate:false,renderWorldCopies:false});
map.addControl(new maplibregl.NavigationControl({visualizePitch:false}),'top-right');
map.addControl(new maplibregl.ScaleControl({maxWidth:90,unit:'metric'}),'bottom-right');

function applyFit(){
  if(!S.fit)return;
  // own fit (cameraForBounds is conservative under the globe projection): web-mercator zoom for the box
  var W=Math.max($('map').clientWidth-110,200),H=Math.max($('map').clientHeight-110,160);
  var s=S.fit[0][0],w=S.fit[0][1],n=S.fit[1][0],e=S.fit[1][1];
  var merc=function(l){return Math.log(Math.tan(Math.PI/4+l*Math.PI/360));};
  var zx=Math.log2(W*360/(256*Math.max(e-w,0.01)));
  var zy=Math.log2(H*Math.PI/(256*Math.max(Math.abs(merc(n)-merc(s)),0.0005)));
  finalCam={center:[(w+e)/2,(s+n)/2],zoom:Math.max(1.5,Math.min(zx,zy,15))};dbg('fit '+JSON.stringify(S.fit)+' -> '+JSON.stringify(finalCam));
}

/* ---------- base switcher ---------- */
(function(){
  var box=$('bases');
  order.forEach(function(k){
    var b=document.createElement('button');b.textContent=(S.labels&&S.labels[k])||k;b.dataset.k=k;
    if(k===initBase)b.className='on';
    b.onclick=function(){
      order.forEach(function(j){if(j!=='vector')map.setLayoutProperty('base-'+j,'visibility',j===k?'visible':'none');});
      VEC_IDS.forEach(function(id){map.setLayoutProperty(id,'visibility',k==='vector'?'visible':'none');});
      if(map.getLayer('tint')){map.setPaintProperty('tint','fill-color',TINT[k].color);map.setPaintProperty('tint','fill-opacity',TINT[k].opacity);}
      Array.prototype.forEach.call(box.children,function(c){c.className=c.dataset.k===k?'on':'';});
    };
    box.appendChild(b);
  });
})();

/* ---------- legend ---------- */
if(S.legend){var L=$('legend');L.style.display='block';
  L.innerHTML='<b>'+S.legend.title+'</b><div class="bar" style="background:'+S.legend.gradient+'"></div>'+
    '<div class="row"><span>'+S.legend.low+'</span><span>'+S.legend.high+'</span></div>'+
    (S.legend.note?'<div class="note">'+S.legend.note+'</div>':'');}

/* ---------- tooltip ---------- */
var tip=$('tip');
function showTip(e,f){tip.innerHTML=f.tip;tip.style.background=f.tip_bg||'#fff';tip.style.color=f.tip_fg||'#111';tip.style.display='block';moveTip(e);}
function moveTip(e){var r=$('wrap').getBoundingClientRect();tip.style.left=(e.clientX-r.left)+'px';tip.style.top=(e.clientY-r.top)+'px';}
function hideTip(){tip.style.display='none';}

/* ---------- features ---------- */
function addMarkers(){
  (S.markers||[]).forEach(function(f){
    var el=document.createElement('div');el.className='hd-mk';
    el.innerHTML=f.html||('<div class="hd-pin" style="background:'+(f.color||'#d33')+'"><span>'+(f.glyph||'')+'</span></div>');
    if(f.tip){el.addEventListener('mouseenter',function(e){showTip(e,f);});el.addEventListener('mousemove',moveTip);el.addEventListener('mouseleave',hideTip);}
    var mk=new maplibregl.Marker({element:el,anchor:f.anchor||'center'}).setLngLat([f.lon,f.lat]);
    if(f.popup){mk.setPopup(new maplibregl.Popup({offset:f.offset!=null?f.offset:16,maxWidth:'260px',closeButton:true}).setHTML(f.popup));}
    mk.addTo(map);
  });
}
function addLines(){
  (S.lines||[]).forEach(function(l,i){
    var id='line'+i;
    map.addSource(id,{type:'geojson',data:{type:'Feature',geometry:{type:'LineString',coordinates:l.coords.map(function(c){return [c[1],c[0]];})}}});
    var paint={'line-color':l.color||'#FF2500','line-width':l.width||2,'line-opacity':l.opacity!=null?l.opacity:.6};
    if(l.dash)paint['line-dasharray']=l.dash;
    map.addLayer({id:id,type:'line',source:id,paint:paint,layout:{'line-cap':'round','line-join':'round'}});
  });
}
function addHeat(){
  if(!S.heat||!S.heat.points||!S.heat.points.length)return;
  map.addSource('heat',{type:'geojson',data:{type:'FeatureCollection',features:S.heat.points.map(function(p){return {type:'Feature',properties:{},geometry:{type:'Point',coordinates:[p[1],p[0]]}};})}});
  var ramp=['interpolate',['linear'],['heatmap-density'],0,'rgba(0,0,0,0)'];
  (S.heat.stops||[[0.2,'#FFF8DC'],[0.5,'#FFA855'],[0.8,'#FF7804'],[1,'#FF6800']]).forEach(function(s){ramp.push(s[0],s[1]);});
  map.addLayer({id:'heat',type:'heatmap',source:'heat',paint:{'heatmap-radius':S.heat.radius||22,'heatmap-intensity':1,'heatmap-color':ramp,'heatmap-opacity':.85}});
}

/* ---------- helicopter landing flourish (same sequence as before, now driven by the map) ---------- */
var landedRegion=null;
function checkLanding(){
  if(!S.regions||!S.regions.length||introRunning)return;
  var z=map.getZoom(),c=map.getCenter(),hit=null;
  if(z>=12){var best=1e9;S.regions.forEach(function(r){var d=Math.hypot(r.lat-c.lat,r.lon-c.lng);if(d<best){best=d;hit=r;}});if(best>0.08)hit=null;}
  var name=hit?hit.name:null;
  if(name!==landedRegion){landedRegion=name;if(name)landHeli(name);}
}
function landHeli(regionName){
  try{
    if(S.heli&&S.heli.paused)return;
    var doc=window.parent.document,heli=doc.getElementById('heli-flyby-global');if(!heli)return;
    var isPt=S.lang==='pt';
    if(!doc.getElementById('heli-landing-style')){var st=doc.createElement('style');st.id='heli-landing-style';
      st.textContent='@keyframes heli-land-sequence{0%{top:var(--heli-cur-top);left:var(--heli-cur-left);transform:rotate(0deg) scale(1)}25%{transform:rotate(-22deg) scale(.95)}50%{top:calc(100vh - 150px);left:48%;transform:rotate(8deg) scale(.88)}75%{top:calc(100vh - 110px);left:48%;transform:rotate(-4deg) scale(.8)}100%{top:calc(100vh - 92px);left:48%;transform:rotate(0deg) scale(.72)}}'+
      '@keyframes heli-takeoff-sequence{0%{top:calc(100vh - 92px);left:48%;transform:rotate(0deg) scale(.72)}35%{top:calc(100vh - 150px);left:48%;transform:rotate(-14deg) scale(.85)}100%{top:64px;left:48%;transform:rotate(-4deg) scale(1)}}'+
      '#heli-landing-pad{position:fixed;left:48%;top:calc(100vh - 58px);width:46px;height:14px;transform:translateX(-50%);border-radius:50%;background:radial-gradient(ellipse at center,rgba(14,117,109,.55),rgba(14,117,109,0) 72%);z-index:999997;opacity:0;transition:opacity .4s ease;pointer-events:none}#heli-landing-pad.show{opacity:1}';
      doc.head.appendChild(st);}
    var pad=doc.getElementById('heli-landing-pad');if(!pad){pad=doc.createElement('div');pad.id='heli-landing-pad';doc.body.appendChild(pad);}
    var toast=doc.getElementById('heli-tab-toast');
    function announce(t,ms){if(!toast)return;toast.textContent=t;toast.classList.add('show');setTimeout(function(){toast.classList.remove('show');},ms);}
    var FLIGHTS=[{name:'heli-fly-v0',duration:7},{name:'heli-fly-v1',duration:11},{name:'heli-fly-v2',duration:9},{name:'heli-fly-v3',duration:6}];
    var rect=heli.getBoundingClientRect();
    heli.style.setProperty('--heli-cur-top',rect.top+'px');
    heli.style.setProperty('--heli-cur-left',((rect.left/doc.documentElement.clientWidth)*100)+'%');
    heli.style.animation='none';void heli.offsetWidth;
    heli.style.animation='heli-land-sequence 2.2s cubic-bezier(.3,.6,.3,1) forwards';
    announce((isPt?'🚁 Pousando em ':'🚁 Landing in ')+regionName+'...',2200);
    setTimeout(function(){pad.classList.add('show');},2100);
    setTimeout(function(){pad.classList.remove('show');announce((isPt?'🚁 Decolando de ':'🚁 Taking off from ')+regionName+'...',2000);
      heli.style.animation='none';void heli.offsetWidth;heli.style.animation='heli-takeoff-sequence 1.8s cubic-bezier(.3,.1,.3,1) forwards';},4300);
    setTimeout(function(){var f=FLIGHTS[Math.floor(Math.random()*FLIGHTS.length)];heli.style.left='0';heli.style.animation='none';void heli.offsetWidth;
      heli.style.animation=f.name+' '+f.duration+'s cubic-bezier(.45,.05,.55,.95) infinite alternate';},6150);
  }catch(e){}
}

/* ---------- intro: the SAME map starts as a planet and dives into the final view ---------- */
var introRunning=false,introTimer=null,barTimer=null;
function fmt(lat,lon){return Math.abs(lat).toFixed(2)+'°'+(lat<0?'S':'N')+' · '+Math.abs(lon).toFixed(2)+'°'+(lon<0?'W':'E');}
function setHud(on){var h=$('hud');if(!intro)return;
  h.innerHTML='<div class="k">HELIPAD DETECTOR</div><div class="t">'+(intro.label||'São Paulo')+'</div><div class="s">'+fmt(intro.target[0],intro.target[1])+'</div>'+(intro.caption?'<div class="c">'+intro.caption+'</div>':'');
  h.style.opacity=on?1:0;}
function endIntro(){
  dbg('endIntro zoom='+map.getZoom());introRunning=false;clearTimeout(introTimer);clearInterval(barTimer);
  $('hud').style.opacity=0;$('skip').style.display='none';$('bar').style.width='0';
  if(intro)$('replay').style.display='block';
  parentFlags[playedKey]=true;
  // ordinary UI comes back
  ['bases','legend'].forEach(function(i){var e=$(i);if(e)e.style.transition='opacity .8s',e.style.opacity=1;});
}
function runIntro(){
  dbg('runIntro');if(!intro||introRunning)return;
  introRunning=true;$('replay').style.display='none';
  ['bases','legend'].forEach(function(i){var e=$(i);if(e)e.style.opacity=0;});
  var ms=intro.ms||9000,t0=performance.now();
  map.jumpTo({center:[intro.target[1]+70,12],zoom:1.0,bearing:0,pitch:0});
  setHud(true);$('skip').style.display='block';
  barTimer=setInterval(function(){$('bar').style.width=Math.min(100,(performance.now()-t0)/(ms+2200)*100)+'%';},120);
  // 1) a calm turn of the planet, 2) a long dive that lands exactly on the final view
  map.easeTo({center:[intro.target[1]+25,8],duration:2200,easing:function(t){return t;}});
  introTimer=setTimeout(function(){
    if(!introRunning)return;
    var flyStart=performance.now();
    map.flyTo({center:finalCam.center,zoom:finalCam.zoom,duration:ms,curve:1.5,essential:true});
    // end on a timer, not on the first 'moveend' (the ease before it fires one when it is interrupted)
    introTimer=setTimeout(function(){if(introRunning){map.jumpTo(finalCam);endIntro();}},ms+150);
  },2200);
}
$('skip').onclick=function(){if(!introRunning)return;clearTimeout(introTimer);map.stop();map.jumpTo(finalCam);endIntro();};
$('replay').onclick=runIntro;
if(intro){$('skip').textContent=intro.skip||'Skip ▸';$('replay').textContent=intro.replay||'↻ Replay';}

/* ---------- boot ---------- */
var vecOk=false,vecErr=0;
function useBase(k){var b=Array.prototype.find.call($('bases').children,function(c){return c.dataset.k===k;});if(b)b.onclick();}
map.on('sourcedata',function(e){if(e.sourceId==='ofm'&&e.tile)vecOk=true;});
map.on('error',function(e){
  dbg('map error src='+(e&&e.sourceId)+' '+(e&&e.error&&e.error.message));
  // vector basemap unreachable (blocked CDN, offline, ...): fall back to the raster Dark base so the map never stays blank
  if(e&&e.sourceId==='ofm'&&!/fonts\/|Source layer/.test((e.error&&e.error.message)||'')&&!vecOk&&++vecErr>=3&&initBase==='vector'&&!window.__vecFell){window.__vecFell=true;dbg('vector basemap failed -> raster fallback');useBase('dark');}
});
map.on('load',function(){
  try{map.setSky({'sky-color':'#04101a','sky-horizon-blend':.5,'horizon-color':'#0e756d','horizon-fog-blend':.6,'fog-color':'#05080b','fog-ground-blend':.9,
    'atmosphere-blend':['interpolate',['linear'],['zoom'],0,1,5,1,7,0]});}catch(e){}
  map.addSource('tint',{type:'geojson',data:{type:'Feature',geometry:{type:'Polygon',coordinates:[[[-180,-85],[-180,85],[180,85],[180,-85],[-180,-85]]]}}});
  map.addLayer({id:'tint',type:'fill',source:'tint',paint:{'fill-color':TINT[initBase].color,'fill-opacity':TINT[initBase].opacity}});
  addLines();addHeat();addMarkers();
  applyFit();
  var started=false;
  function go(){
    if(started)return;
    var w=$('map');if(w.clientWidth<60||w.clientHeight<60)return;
    started=true;dbg('go size '+w.clientWidth+'x'+w.clientHeight+' playIntro='+playIntro);map.resize();applyFit();applyFit();
    if(playIntro){runIntro();}else{map.jumpTo(finalCam);}
  }
  // iframes in hidden tabs have no size yet: wait until the map is actually visible
  if('IntersectionObserver' in window){var io=new IntersectionObserver(function(en){if(en[en.length-1].isIntersecting)go();},{threshold:.25});io.observe($('wrap'));}
  window.addEventListener('resize',function(){map.resize();go();});
  setTimeout(go,300);
  map.on('moveend',checkLanding);
});
window.__hdMap=map;
})();
</script></body></html>
"""
