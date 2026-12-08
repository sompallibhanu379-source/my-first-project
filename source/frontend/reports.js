// User-reviewed local reports. No automatic saving or location inference.
(() => {
  const el = id => document.getElementById(id);
  let upload = null, live = null, draft = null, location = null, draftVersion = 0;
  let saving = false;
  const cloudMode=document.documentElement.dataset.storage==='supabase';
  if(cloudMode){
    const notice=el('storageNotice');notice.textContent='CLOUD STAGING: New reports, coordinates and evidence are sent to the configured Supabase project. Existing SQLite reports stay on this Mac. Do not save private evidence.';notice.classList.remove('hidden');
    el('reportSave').textContent='Save report to cloud';
    el('reportConsent').parentElement.lastChild.textContent=' I reviewed the detection and location, have permission to upload evidence and agree to store this report and coordinates in the private Supabase project. Avoid identifiable people and number plates.';
    el('autoReportConsent').parentElement.lastChild.textContent=' While using the camera, I allow qualifying detections and device coordinates to be automatically uploaded to the configured Supabase project. I have permission to record the scene. Avoid people and number plates.';
  }
  let autoGeneration=0, autoBusy=false, positives=0, negatives=0, episode=false, lastAttempt=0;
  const autoStatus = msg => { el('autoReportStatus').textContent=msg; };
  function stopAuto(){ autoGeneration++; el('autoReportConsent').checked=false; positives=0; negatives=0; episode=false; autoStatus('Automatic saving is off.'); }
  el('autoReportConsent').onchange=()=>{ if(!el('autoReportConsent').checked){stopAuto();return;} autoGeneration++; positives=0;negatives=0;episode=false;autoStatus('Enabled. Waiting for qualifying live detections.'); };
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stopAuto();});
  window.addEventListener('pagehide',stopAuto);
  const status = msg => { el('reportStatus').textContent = msg; };
  const eligible = (data, count) => data?.model_type === 'custom' && Number.isInteger(count) && count > 0;
  const score = data => {
    const values = (data.detections || []).map(x => x.confidence).filter(x => Number.isFinite(x) && x >= 0 && x <= 1);
    return values.length ? Math.max(...values) : null;
  };
  function candidate(type, data) {
    const count = type === 'video' ? data.detections_total : data.count;
    if (!eligible(data, count)) return null;
    return {type, count, confidence:score(data), detected_at:new Date().toISOString(),
      evidence: type === 'live' ? 'data:image/jpeg;base64,' + data.image_base64 : null,
      imageUrl:type === 'image' ? data.image_url : null};
  }
  window.RoadReports = {
    resetUpload() { upload = null; el('reportUpload').disabled = true; },
    setUpload(type,data) { upload = candidate(type,data); el('reportUpload').disabled = !upload; },
    setLive(data) { live = data ? candidate('live',data) : null; el('reportLive').disabled = !live; if(data) maybeAuto(live,data); else { positives=0; negatives=0; } },
    stopAuto
  };
  async function maybeAuto(item,data) {
    if(!el('autoReportConsent').checked || document.hidden || !stream) return;
    if(data.count===0){ positives=0; if(++negatives>=3)episode=false; return; }
    negatives=0;
    if(!item || item.confidence===null || item.confidence<.5){positives=0;return;}
    if(++positives<3 || episode || autoBusy || Date.now()-lastAttempt<30000) return;
    episode=true; autoBusy=true; lastAttempt=Date.now();
    const gen=autoGeneration;
    const active=()=>gen===autoGeneration&&el('autoReportConsent').checked&&!document.hidden&&!!stream;
    autoStatus('Detection found. Requesting fresh device location...');
    try {
      if(!window.isSecureContext || !navigator.geolocation)throw Error('Location unavailable in this browser.');
      const pos=await new Promise((resolve,reject)=>navigator.geolocation.getCurrentPosition(resolve,reject,{enableHighAccuracy:true,maximumAge:0,timeout:10000}));
      if(!active())return;
      const {latitude,longitude,accuracy}=pos.coords;
      if(![latitude,longitude,accuracy,pos.timestamp].every(Number.isFinite)||Math.abs(latitude)>90||Math.abs(longitude)>180||accuracy<0||accuracy>200||Math.abs(pos.timestamp-Date.now())>30000||Math.abs(pos.timestamp-Date.parse(item.detected_at))>30000)throw Error('Location too imprecise or stale; use a manual report.');
      const body={submission_id:crypto.randomUUID(),source:'live',detection_count:item.count,max_confidence:item.confidence,
        detected_at:item.detected_at,latitude,longitude,location_source:'device',accuracy_m:accuracy,
        location_captured_at:new Date(pos.timestamp).toISOString(),notes:'Automatic live observation; unverified device location.',consent:true,
        evidence_jpeg:item.evidence.split(',')[1]};
      if(!active())return;
      const response=await fetch('/api/reports',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
      const saved=await response.json();
      if(!response.ok)throw Error(typeof saved.detail==='string'?saved.detail:'Save rejected.');
      if(active())autoStatus('Saved automatically · '+saved.id+' · pending review.');
      window.RoadDashboard?.refresh();
    }catch(error){if(active())autoStatus('Not saved: '+(error.message||'Location denied or unavailable.')+' Show a clear scene before trying again.');}
    finally{autoBusy=false;}
  }
  function clearDraft() {
    draftVersion++;
    draft = null; location = null;
    el('reportForm').reset();
    el('reportForm').classList.add('hidden');
    el('reportImage').removeAttribute('src');
    el('reportImage').classList.add('hidden');
    el('reportLocationInfo').textContent = 'Manual location: enter coordinates from a map.';
  }
  async function jpegFromImage(url) {
    if (!/^\/api\/output\/[a-f0-9]{32}\.jpg$/.test(url || '')) throw Error('Invalid evidence URL');
    const image = new Image();
    image.src = url;
    await image.decode();
    const scale = Math.min(1, 640 / Math.max(image.naturalWidth,image.naturalHeight));
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1,Math.round(image.naturalWidth*scale));
    canvas.height = Math.max(1,Math.round(image.naturalHeight*scale));
    canvas.getContext('2d').drawImage(image,0,0,canvas.width,canvas.height);
    return canvas.toDataURL('image/jpeg',.8);
  }
  async function openDraft(item) {
    if (!item || saving) return;
    clearDraft();
    const version = draftVersion;
    status('Preparing report evidence...');
    try {
      const evidence = item.type === 'image' ? await jpegFromImage(item.imageUrl) : item.evidence;
      if (version !== draftVersion) return;
      draft = {...item,evidence,submission_id:crypto.randomUUID()};
      el('reportSummary').textContent = item.type + ' · ' + item.count + (item.type==='video'?' frame-level detections':' detections') + (item.confidence===null?'':' · max confidence '+(item.confidence*100).toFixed(1)+'%');
      el('reportTime').textContent = 'Analyzed: '+new Date(item.detected_at).toLocaleString();
      el('reportEvidenceNote').textContent = evidence ? 'Review the annotated image before saving.' : 'Video summary only: no clip or evidence image will be stored.';
      if(evidence){el('reportImage').src=evidence;el('reportImage').classList.remove('hidden');}
      el('reportForm').classList.remove('hidden');
      status('Draft ready. Confirm the observation location.');
      window.location.hash = 'reports';
    } catch(error) { if(version===draftVersion) status('Could not prepare evidence: '+error.message); }
  }
  el('reportUpload').onclick=()=>openDraft(upload);
  el('reportLive').onclick=()=>{const snapshot=live;if(snapshot){stopCamera();openDraft(snapshot);}};
  el('reportDiscard').onclick=()=>{if(!saving){clearDraft();status('Draft discarded.');}};
  el('reportUseGps').onclick=()=>{
    if(!capturedLocation){el('reportLocationInfo').textContent='No device location captured. Use the GPS section first.';return;}
    location={...capturedLocation};
    el('reportLat').value=location.latitude;
    el('reportLon').value=location.longitude;
    el('reportConsent').checked=false;
    el('reportLocationInfo').textContent='Device position, ±'+Math.round(location.accuracy)+' m, captured '+new Date(location.timestamp).toLocaleString()+'. Confirm this matches the observation.';
  };
  for(const id of ['reportLat','reportLon']) el(id).oninput=()=>{
    location=null;el('reportConsent').checked=false;
    el('reportLocationInfo').textContent='Manual location: verify the coordinates correspond to the road damage.';
  };
  el('reportForm').onsubmit=async event=>{
    event.preventDefault();
    if(!draft || saving || !el('reportForm').reportValidity())return;
    const lat=el('reportLat').valueAsNumber, lon=el('reportLon').valueAsNumber;
    if(!Number.isFinite(lat)||!Number.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180){status('Invalid coordinates.');return;}
    const body={submission_id:draft.submission_id,source:draft.type,detection_count:draft.count,max_confidence:draft.confidence,
      detected_at:draft.detected_at,latitude:lat,longitude:lon,
      location_source:location?'device':'manual',accuracy_m:location?.accuracy??null,
      location_captured_at:location?new Date(location.timestamp).toISOString():null,
      notes:el('reportNotes').value,consent:el('reportConsent').checked,
      evidence_jpeg:draft.evidence?.split(',')[1]??null};
    saving=true;
    const controls=[...el('reportForm').querySelectorAll('input,textarea,button')];
    controls.forEach(x=>x.disabled=true);
    status(cloudMode?'Saving report to Supabase...':'Saving report to the local database...');
    try{
      const response=await fetch('/api/reports',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
      const data=await response.json();
      if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:'Report rejected. Check fields.');
      clearDraft();
      status((cloudMode?'Saved to cloud. Report ID: ':'Saved locally. Report ID: ')+data.id+' · Status: pending review. View Reports dashboard.');
      window.RoadDashboard?.refresh();
    }catch(error){status('Could not save report: '+error.message);}
    finally{saving=false;controls.forEach(x=>x.disabled=false);}
  };
})();
