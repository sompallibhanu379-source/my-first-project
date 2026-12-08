(() => {
  const el=id=>document.getElementById(id), ns='http://www.w3.org/2000/svg';
  const colors={pending:'#d97706',reviewed:'#2563eb',repair_reported:'#16834a'};
  function element(tag,attributes={},text){const n=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attributes))n.setAttribute(k,v);if(text!==undefined)n.textContent=text;return n;}
  function render(rows){
    const box=el('reportPlot'),detail=el('plotDetail');box.replaceChildren();detail.replaceChildren();
    const points=rows.filter(r=>Number.isFinite(r.latitude)&&Number.isFinite(r.longitude));
    el('plotStatus').textContent=points.length?points.length+' mapped observations · amber pending, blue reviewed, green repair reported.':'No saved locations in this selection.';
    if(!points.length)return;
    const lat=points.map(r=>r.latitude),lon=points.map(r=>r.longitude);
    const midLat=(Math.min(...lat)+Math.max(...lat))/2,midLon=(Math.min(...lon)+Math.max(...lon))/2;
    const lonFactor=Math.max(.05,Math.cos(midLat*Math.PI/180));
    const span=Math.max(.002,(Math.max(...lat)-Math.min(...lat))*1.2,(Math.max(...lon)-Math.min(...lon))*lonFactor*1.2*280/560);
    const sx=x=>320+(x-midLon)*lonFactor*280/span,sy=y=>160-(y-midLat)*280/span;
    const svg=element('svg',{viewBox:'0 0 640 320',role:'group','aria-label':'Interactive report coordinate plot, north up'});
    for(let i=0;i<7;i++){const x=40+i*560/6;svg.append(element('line',{x1:x,y1:20,x2:x,y2:300,stroke:'currentColor',opacity:'.10'}));}
    for(let i=0;i<5;i++){const y=20+i*70;svg.append(element('line',{x1:40,y1:y,x2:600,y2:y,stroke:'currentColor',opacity:'.10'}));}
    svg.append(element('text',{x:16,y:20,fill:'currentColor','font-size':12},'N ↑'));
    const select=r=>{
      detail.replaceChildren();
      const caption=document.createElement('p');caption.textContent=r.source+' · '+r.detection_count+' detections · '+r.status+' · '+r.latitude.toFixed(6)+', '+r.longitude.toFixed(6);detail.append(caption);
      const button=document.createElement('button');button.className='secondary';button.textContent='View report details';button.onclick=()=>el('report-'+r.id)?.scrollIntoView({behavior:'smooth',block:'start'});detail.append(button);
      const map=document.createElement('a');map.className='secondary';map.textContent='Open street map (shares location)';map.target='_blank';map.rel='noopener noreferrer';map.href='https://www.openstreetmap.org/?mlat='+r.latitude+'&mlon='+r.longitude+'#map=16/'+r.latitude+'/'+r.longitude;detail.append(map);
    };
    const picker=document.createElement('select');picker.setAttribute('aria-label','Select report location');const placeholder=document.createElement('option');placeholder.textContent='Select a report (including overlapping markers)';placeholder.value='';picker.append(placeholder);
    points.forEach((r,i)=>{
      const marker=element('circle',{cx:sx(r.longitude),cy:sy(r.latitude),r:7,fill:colors[r.status]||'#777',stroke:'currentColor','stroke-width':1,tabindex:0,role:'button','aria-label':'Report '+(i+1)+', '+r.status});
      marker.append(element('title',{},'Report '+(i+1)+' · '+r.status));const choose=()=>{picker.value=String(i);select(r);};marker.addEventListener('click',choose);marker.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();choose();}});svg.append(marker);
      const option=document.createElement('option');option.value=String(i);option.textContent='Report '+(i+1)+' · '+r.source+' · '+r.status;picker.append(option);
    });
    picker.onchange=()=>{if(picker.value!=='')select(points[Number(picker.value)]);else detail.replaceChildren();};box.append(svg,picker);
  }
  window.RoadPlot={render};
})();
