(() => {
  const el=id=>document.getElementById(id);
  let library,reportMap,reportPin,reportCircle,dashMap,dashLayer,rows=[],reportVersion=0,dashVersion=0;
  const valid=(lat,lon)=>Number.isFinite(lat)&&Number.isFinite(lon)&&Math.abs(lat)<=85.0511&&Math.abs(lon)<=180;
  const fields=()=>[el('reportLat').valueAsNumber,el('reportLon').valueAsNumber];
  function load(){
    if(library)return library;
    const css=document.createElement('link'),script=document.createElement('script');
    css.rel='stylesheet';css.href='https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css';css.integrity='sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=';css.crossOrigin='anonymous';
    script.src='https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js';script.integrity='sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=';script.crossOrigin='anonymous';
    const ready=n=>new Promise((resolve,reject)=>{n.onload=resolve;n.onerror=()=>reject(Error('Map library could not load. Check internet access.'));});
    library=Promise.all([ready(css),ready(script)]).then(()=>{if(!window.L)throw Error('Map library unavailable.');return window.L;}).catch(error=>{css.remove();script.remove();library=null;throw error;});
    document.head.append(css,script);return library;
  }
  function create(id,status){
    const map=L.map(id,{maxZoom:19,minZoom:2,worldCopyJump:true,scrollWheelZoom:false});
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}).on('tileerror',()=>{el(status).textContent='Some street tiles could not load. Try zooming or retry later.';}).addTo(map);
    return map;
  }
  function pinIcon(color){
    return L.divIcon({className:'roadsight-pin',html:'<span style="background:'+color+'"></span>',iconSize:[22,22],iconAnchor:[11,11]});
  }
  function syncReport(pos){
    if(!reportMap)return;
    const [lat,lon]=fields();
    if(reportPin){reportPin.remove();reportPin=null;}
    if(reportCircle){reportCircle.remove();reportCircle=null;}
    if(!valid(lat,lon))return;
    reportPin=L.marker([lat,lon],{draggable:true,icon:pinIcon('#dc2626'),title:'Drag to correct location'}).addTo(reportMap);
    reportPin.on('dragend',()=>{const p=reportPin.getLatLng().wrap();pick(p.lat,p.lng);});
    if(pos&&Number.isFinite(pos.accuracy)&&pos.accuracy>0&&pos.accuracy<=100000)reportCircle=L.circle([lat,lon],{radius:pos.accuracy,color:'#2563eb',fillOpacity:.08,interactive:false}).addTo(reportMap);
    reportMap.setView([lat,lon],Math.max(reportMap.getZoom(),16));
  }
  function pick(lat,lon){
    if(!valid(lat,lon))return;
    if(api.onPick?.(lat,lon)){syncReport();el('reportMapStatus').textContent='Pin moved. Review the selected road and save the report when ready.';}
    else syncReport();
  }
  function closeReport(){
    reportVersion++;
    if(reportMap)reportMap.remove();reportMap=null;reportPin=null;reportCircle=null;
    el('reportStreetMap').classList.add('hidden');el('reportMapClose').classList.add('hidden');el('reportMapOpen').disabled=false;el('reportMapStatus').textContent='';
  }
  el('reportMapOpen').onclick=async()=>{
    if(reportMap){reportMap.invalidateSize();return;}
    const version=++reportVersion;el('reportMapOpen').disabled=true;el('reportMapClose').classList.remove('hidden');el('reportMapStatus').textContent='Loading street map…';
    try{
      await load();if(version!==reportVersion)return;
      el('reportStreetMap').classList.remove('hidden');
      reportMap=create('reportStreetMap','reportMapStatus');
      const p=fields();reportMap.setView(valid(...p)?p:[0,0],valid(...p)?16:2);
      reportMap.on('click',e=>{const p=e.latlng.wrap();pick(p.lat,p.lng);});
      syncReport();reportMap.invalidateSize();
      el('reportMapStatus').textContent='Pan or zoom to explore. Click a road or drag the red pin to correct the location.';
    }catch(error){if(version===reportVersion){closeReport();el('reportMapStatus').textContent=error.message;}}
  };
  el('reportMapClose').onclick=closeReport;
  function fit(){
    if(!dashMap)return;
    const coords=rows.filter(r=>valid(r.latitude,r.longitude)).map(r=>[r.latitude,r.longitude]);
    if(coords.length)dashMap.fitBounds(coords,{maxZoom:16,padding:[24,24]});
    else dashMap.setView([0,0],2);
  }
  function setDashboard(next){
    rows=next;
    if(!dashMap)return;
    dashLayer.clearLayers();
    const colors={pending:'#d97706',reviewed:'#2563eb',repair_reported:'#16834a'};
    for(const r of rows){
      if(!valid(r.latitude,r.longitude))continue;
      const marker=L.marker([r.latitude,r.longitude],{icon:pinIcon(colors[r.status]||'#777'),title:'Saved '+r.source+' report'}).addTo(dashLayer);
      const popup=document.createElement('div'),p=document.createElement('p'),b=document.createElement('button');
      p.textContent=r.source+' · '+r.status+' · '+r.detection_count+' detections';b.type='button';b.textContent='View saved report';b.onclick=()=>el('report-'+r.id)?.scrollIntoView({block:'start',behavior:'smooth'});popup.append(p,b);marker.bindPopup(popup);
    }
    el('dashMapStatus').textContent=rows.filter(r=>valid(r.latitude,r.longitude)).length+' visible report markers. Pan, zoom or fit markers.';
  }
  function clearDashboard(){
    dashVersion++;rows=[];
    if(dashMap)dashMap.remove();dashMap=null;dashLayer=null;
    el('dashStreetMap').classList.add('hidden');el('dashMapClose').classList.add('hidden');el('dashMapFit').classList.add('hidden');el('dashMapOpen').disabled=false;el('dashMapStatus').textContent='';
  }
  el('dashMapOpen').onclick=async()=>{
    if(dashMap)return;
    const version=++dashVersion;el('dashMapOpen').disabled=true;el('dashMapClose').classList.remove('hidden');el('dashMapStatus').textContent='Loading street map…';
    try{
      await load();if(version!==dashVersion)return;
      el('dashStreetMap').classList.remove('hidden');dashMap=create('dashStreetMap','dashMapStatus');dashLayer=L.layerGroup().addTo(dashMap);
      fit();setDashboard(rows);dashMap.invalidateSize();el('dashMapFit').classList.remove('hidden');
    }catch(error){if(version===dashVersion){const keep=rows;clearDashboard();rows=keep;el('dashMapStatus').textContent=error.message;}}
  };
  el('dashMapClose').onclick=()=>{const keep=rows;clearDashboard();rows=keep;};
  el('dashMapFit').onclick=fit;
  const api={syncReport,closeReport,setDashboard,clearDashboard,onPick:null};
  window.RoadMaps=api;
})();
