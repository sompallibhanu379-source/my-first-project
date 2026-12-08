(() => {
  const el=id=>document.getElementById(id);
  const headers={'X-RoadSight-Local':'1'};
  if(document.documentElement.dataset.storage==='supabase'){
    document.querySelector('#dashboard .panelhead .muted').textContent='Private cloud staging reports. Local dashboard access only; not a public admin interface.';
  }
  let refreshVersion=0, currentFilter='all';
  const filterLabels={all:'All reports',pending:'Pending review',reviewed:'Reviewed',repair_reported:'Repair reported'};
  const labels={pending:'Pending review',reviewed:'Reviewed',repair_reported:'Repair reported'};
  function node(tag,text,cls){const n=document.createElement(tag); if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
  async function request(url,opts={}){
    const res=await fetch(url,{...opts,headers,cache:'no-store'});
    if(!res.ok){let msg='Request failed ('+res.status+')';try{const data=await res.json();if(typeof data.detail==='string')msg=data.detail;}catch{}throw Error(msg);}
    return res;
  }
  function card(report){
    const n=node('article',undefined,'saved-report stat');
    n.append(node('h3',report.source.toUpperCase()+' · '+report.detection_count+(report.source==='video'?' frame detections':' detections')));
    n.append(node('p',labels[report.status]||report.status,'tag'));
    n.append(node('p','Analyzed: '+new Date(report.detected_at).toLocaleString(),'muted'));
    n.append(node('p','Saved: '+new Date(report.created_at).toLocaleString(),'muted'));
    n.append(node('p','Location: '+report.latitude.toFixed(6)+', '+report.longitude.toFixed(6)+' · '+report.location_source+(report.accuracy_m===null?'':' · ±'+Math.round(report.accuracy_m)+' m')));
    if(report.max_confidence!==null)n.append(node('p','Maximum confidence: '+(report.max_confidence*100).toFixed(1)+'%'));
    if(report.notes)n.append(node('p',report.notes,'muted'));
    n.append(node('p','ID: '+report.id,'tiny muted'));
    const actions=node('div',undefined,'actions');
    const map=node('a','Open map','secondary');map.href='https://www.openstreetmap.org/?mlat='+report.latitude+'&mlon='+report.longitude+'#map=16/'+report.latitude+'/'+report.longitude;map.target='_blank';map.rel='noopener noreferrer';actions.append(map);
    if(report.has_evidence){
      const show=node('button','Show evidence','secondary');
      show.onclick=async()=>{show.disabled=true;try{const res=await request('/api/reports/'+report.id+'/evidence');const blob=await res.blob();const reader=new FileReader();reader.onload=()=>{if(n.isConnected){const image=node('img');image.alt='Saved annotated evidence';image.className='saved-evidence';image.src=reader.result;n.append(image);show.textContent='Evidence loaded';}};reader.onerror=()=>{show.disabled=false;el('dashStatus').textContent='Could not read evidence.';};reader.readAsDataURL(blob);}catch(e){show.disabled=false;el('dashStatus').textContent=e.message;}};actions.append(show);
    }
    const select=node('select');select.setAttribute('aria-label','Report review status');
    for(const [value,label] of Object.entries(labels)){const option=node('option',label);option.value=value;select.append(option);}select.value=report.status;
    const update=node('button','Update status','secondary');update.onclick=async()=>{update.disabled=true;try{await request('/api/reports/'+report.id+'/status/'+select.value,{method:'POST'});await refresh();}catch(e){el('dashStatus').textContent=e.message;update.disabled=false;}};actions.append(select,update);
    const del=node('button','Delete report','secondary');del.onclick=async()=>{if(!confirm('Delete this saved report and its evidence from the selected database?'))return;del.disabled=true;try{await request('/api/reports/'+report.id,{method:'DELETE'});await refresh();}catch(e){el('dashStatus').textContent=e.message;del.disabled=false;}};actions.append(del);
    n.append(actions);return n;
  }
  async function refresh(){
    const version=++refreshVersion;
    try{
      const response=await request('/api/reports?filter='+encodeURIComponent(currentFilter));const data=await response.json();if(version!==refreshVersion)return;
      el('dashTotal').textContent=data.counts.total;el('dashPending').textContent=data.counts.pending;el('dashReviewed').textContent=data.counts.reviewed;el('dashRepaired').textContent=data.counts.repair_reported;
      el('dashList').replaceChildren(...data.reports.map(card));el('dashStatus').textContent=data.reports.length?'Showing '+data.reports.length+' of '+data.counts[currentFilter==='all'?'total':currentFilter]+' matching reports.':'No reports match this status.';
    }catch(e){if(version===refreshVersion){el('dashList').replaceChildren();for(const id of ['dashTotal','dashPending','dashReviewed','dashRepaired'])el(id).textContent='—';el('dashStatus').textContent=e.message;}}
  }
  window.RoadDashboard={refresh};el('refreshReports').onclick=refresh;
  document.querySelectorAll('.dashboard-filter').forEach(button=>button.onclick=()=>{
    currentFilter=button.dataset.filter;
    document.querySelectorAll('.dashboard-filter').forEach(x=>x.setAttribute('aria-pressed',String(x===button)));
    el('dashFilterTitle').textContent=filterLabels[currentFilter];
    el('dashList').replaceChildren();el('dashStatus').textContent='Loading reports…';refresh();
  });
  window.addEventListener('hashchange',()=>{if(location.hash==='#dashboard')refresh();});
  refresh();
  const toggle=el('themeToggle');
  function theme(value){document.documentElement.dataset.theme=value;toggle.textContent=value==='dark'?'Light mode':'Dark mode';toggle.setAttribute('aria-pressed',String(value==='dark'));}
  let saved='light';try{saved=localStorage.getItem('roadsight-theme')==='dark'?'dark':'light';}catch{}theme(saved);
  toggle.onclick=()=>{const value=document.documentElement.dataset.theme==='dark'?'light':'dark';theme(value);try{localStorage.setItem('roadsight-theme',value);}catch{}};
})();
