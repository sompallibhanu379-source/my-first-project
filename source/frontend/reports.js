// User-reviewed reports and opt-in automatic live observations.
(() => {
  const el = id => document.getElementById(id);
  let upload = null, live = null, draft = null, location = null, draftVersion = 0;
  let saving = false, gpsVersion = 0, gpsPending = false;
  const cloudMode=document.documentElement.dataset.storage==='supabase';
  if(document.documentElement.dataset.pilot==='1')el('pilotUsage').classList.remove('hidden');
  if(cloudMode){
    const notice=el('storageNotice');notice.textContent='Cloud storage selected · New reports, coordinates and evidence are sent to Supabase. Avoid private evidence.';notice.classList.remove('hidden');
    el('reportSave').textContent='Save report to cloud';
    el('reportConsent').parentElement.lastChild.textContent=' I reviewed the detection and location, have permission to upload evidence and agree to store this report and coordinates in the private Supabase project. Avoid identifiable people and number plates.';
    el('autoReportConsent').parentElement.lastChild.textContent=' While using the camera, I allow qualifying detections and device coordinates to be automatically uploaded to the configured Supabase project. I have permission to record the scene. Avoid people and number plates.';
  }
  let autoGeneration=0, autoBusy=false, autoReady=false, positives=0, negatives=0, episode=false, lastAttempt=0;
  const autoStatus = msg => { el('autoReportStatus').textContent=msg; };
  function stopAuto(){ autoGeneration++; autoReady=false; el('autoReportConsent').checked=false; positives=0; negatives=0; episode=false; autoStatus('Automatic saving is off.'); }
  // Browsers may return an older fix even when a fresh position was requested.
  // A manually reviewed report may use it with a warning; automatic reports may not.
  function freshLocation({review=false}={}) {
    if(!window.isSecureContext || !navigator.geolocation) return Promise.reject(Error('Location requires HTTPS or localhost and a supported browser.'));
    return new Promise((resolve,reject)=>navigator.geolocation.getCurrentPosition(pos=>{
      try {
        resolve(window.RoadLocation.validate(pos, {review}));
      } catch(error) { reject(error); }
    },err=>reject(Error(({1:'Location permission denied. Allow location in your browser settings.',2:'Device location unavailable.',3:'Location request timed out.'})[err.code]||'Location capture failed.')), {enableHighAccuracy:true,maximumAge:review?60000:0,timeout:20000}));
  }
  el('autoReportConsent').onchange=async()=>{
    if(!el('autoReportConsent').checked){stopAuto();return;}
    const gen=++autoGeneration;autoReady=false;positives=0;negatives=0;episode=false;
    autoStatus('Requesting location permission for automatic live reports...');
    try{
      const pos=await freshLocation();
      if(gen!==autoGeneration||!el('autoReportConsent').checked)return;
      autoReady=true;
      autoStatus('Location enabled (±'+Math.round(pos.accuracy)+' m). Start camera; qualifying detections will be saved automatically with a fresh location.');
    }catch(error){
      if(gen===autoGeneration){stopAuto();autoStatus('Automatic saving off: '+error.message+' Enable again to retry.');}
    }
  };
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stopAuto();});
  window.addEventListener('pagehide',stopAuto);
  const status = msg => { el('reportStatus').textContent = msg; };
  const eligible = (data, count) => data?.model_type === 'custom' && Number.isInteger(count) && count > 0;
  const score = data => {
    const values = (data.detections || []).map(x => x.confidence).filter(x => Number.isFinite(x) && x >= 0 && x <= 1);
    return values.length ? Math.max(...values) : null;
  };
  function candidate(type, data, capturedAt) {
    const count = type === 'video' ? data.detections_total : data.count;
    if (!eligible(data, count)) return null;
    return {type, count, confidence:score(data), report_token:data.report_token??null, detected_at:capturedAt||new Date().toISOString(),
      evidence: type === 'live' ? 'data:image/jpeg;base64,' + data.image_base64 : (data.report_evidence?'data:image/jpeg;base64,'+data.report_evidence:null),
      imageUrl:type === 'image' ? data.image_url : null};
  }
  window.RoadReports = {
    resetUpload() { upload = null; el('reportUpload').disabled = true; },
    setUpload(type,data) { upload = candidate(type,data); el('reportUpload').disabled = !upload; },
    setLive(data,capturedAt) { live = data ? candidate('live',data,capturedAt) : null; el('reportLive').disabled = !live; if(data) maybeAuto(live,data); else { positives=0; negatives=0; } },
    stopAuto
  };
  async function maybeAuto(item,data) {
    if(!autoReady || !el('autoReportConsent').checked || document.hidden || !stream) return;
    if(data.count===0){ positives=0; if(++negatives>=3)episode=false; return; }
    negatives=0;
    if(!item || item.confidence===null || item.confidence<.5){positives=0;return;}
    if(++positives<3 || episode || autoBusy || Date.now()-lastAttempt<30000) return;
    autoBusy=true; lastAttempt=Date.now();
    const gen=autoGeneration;
    const active=()=>gen===autoGeneration&&el('autoReportConsent').checked&&!document.hidden&&!!stream;
    autoStatus('Detection found. Requesting fresh device location...');
    try {
      const pos=await freshLocation();
      if(!active())return;
      const {latitude,longitude,accuracy}=pos;
      if(![latitude,longitude,accuracy,pos.timestamp].every(Number.isFinite)||Math.abs(latitude)>90||Math.abs(longitude)>180||accuracy<0||accuracy>200||Math.abs(pos.timestamp-Date.now())>30000||Math.abs(pos.timestamp-Date.parse(item.detected_at))>30000)throw Error('Location too imprecise or stale; use a manual report.');
      const body={submission_id:crypto.randomUUID(),report_token:item.report_token,source:'live',detection_count:item.count,max_confidence:item.confidence,
        detected_at:item.detected_at,latitude,longitude,location_source:'device',accuracy_m:accuracy,
        location_captured_at:new Date(pos.timestamp).toISOString(),notes:'Automatic live observation; unverified device location.',consent:true,
        evidence_jpeg:item.evidence.split(',')[1]};
      if(!active())return;
      if(negatives>=3){autoStatus('Scene changed before saving; waiting for the next detection.');return;}
      episode=true; // After submitting, do not repeat an ambiguous save until the scene clears.
      const response=await fetch('/api/reports',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
      const saved=await response.json();
      if(!response.ok)throw Error(typeof saved.detail==='string'?saved.detail:'Save rejected.');
      if(active())autoStatus('Saved automatically · '+saved.id+' · pending review.');
      window.RoadDashboard?.refresh();
    }catch(error){if(active())autoStatus('Not saved: '+(error.message||'Location denied or unavailable.')+(episode?' Show a clear scene before trying again.':' Will retry after the cooldown if a pothole remains visible.'));}
    finally{autoBusy=false;}
  }
  function clearDraft() {
    draftVersion++;gpsVersion++;gpsPending=false;
    window.RoadMaps.closeReport();
    el('reportUseGps').disabled=false;el('reportSave').disabled=false;
    draft = null; location = null;
    el('reportForm').reset();
    el('reportForm').classList.add('hidden');
    el('reportImage').removeAttribute('src');
    el('reportImage').classList.add('hidden');
    el('reportLocationInfo').textContent = 'Use my current location to fill coordinates automatically, or enter the original observation location manually.';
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
  function goToReport() {
    if(window.location.hash!=='#reports')window.location.hash='reports';
    el('reports').scrollIntoView({block:'start',behavior:'instant'});
  }
  async function openDraft(item) {
    if (!item || saving) return;
    clearDraft();
    const version = draftVersion;
    status('Preparing report evidence...');
    goToReport();
    try {
      const evidence = item.evidence || (item.type === 'image' ? await jpegFromImage(item.imageUrl) : null);
      if (version !== draftVersion) return;
      draft = {...item,evidence,submission_id:crypto.randomUUID()};
      el('reportSummary').textContent = item.type + ' · ' + item.count + (item.type==='video'?' frame-level detections':' detections') + (item.confidence===null?'':' · max confidence '+(item.confidence*100).toFixed(1)+'%');
      el('reportTime').textContent = 'Analyzed: '+new Date(item.detected_at).toLocaleString();
      el('reportEvidenceNote').textContent = evidence ? 'Review the annotated image before saving.' : 'Video summary only: no clip or evidence image will be stored.';
      if(evidence){el('reportImage').src=evidence;el('reportImage').classList.remove('hidden');}
      el('reportForm').classList.remove('hidden');
      status('Draft ready. Confirm the observation location.');
      requestAnimationFrame(()=>{if(version===draftVersion)goToReport();});
    } catch(error) { if(version===draftVersion) status('Could not prepare evidence: '+error.message); }
  }
  el('reportUpload').onclick=()=>openDraft(upload);
  el('reportLive').onclick=()=>{const snapshot=live;if(snapshot){stopCamera();openDraft(snapshot);}};
  el('reportDiscard').onclick=()=>{if(!saving){clearDraft();status('Draft discarded.');}};
  el('reportUseGps').onclick=async()=>{
    if(!draft || saving || gpsPending)return;
    const version=++gpsVersion;
    gpsPending=true;el('reportUseGps').disabled=true;el('reportSave').disabled=true;
    el('reportConsent').checked=false;
    el('reportLocationInfo').textContent='Requesting current device location...';
    try{
      const pos=await freshLocation({review:true});
      if(version!==gpsVersion || !draft)return;
      location=pos.timestamp===null?null:pos;
      el('reportLat').value=pos.latitude;
      el('reportLon').value=pos.longitude;
      window.RoadMaps.syncReport(pos);
      el('reportConsent').checked=false;
      const timeText=pos.timestamp===null?'Browser did not provide a reliable capture time; coordinates will be saved as manually confirmed.':('Location time: '+new Date(pos.timestamp).toLocaleString()+'.'+(pos.stale?' Older browser location: verify or retry before saving.':''));
      el('reportLocationInfo').textContent='Coordinates filled automatically · accuracy ±'+Math.round(pos.accuracy)+' m. '+timeText+(pos.accuracy>200?' Low location accuracy.':'')+' Confirm this is where the road damage was observed.';
    }catch(error){
      if(version===gpsVersion)el('reportLocationInfo').textContent=error.message+' Existing coordinates were not changed. Retry or enter the observation location manually.';
    }finally{
      if(version===gpsVersion){gpsPending=false;el('reportUseGps').disabled=false;el('reportSave').disabled=false;}
    }
  };
  for(const id of ['reportLat','reportLon']) el(id).oninput=()=>{
    gpsVersion++;gpsPending=false;el('reportUseGps').disabled=false;el('reportSave').disabled=false;
    location=null;el('reportConsent').checked=false;
    el('reportLocationInfo').textContent='Manual location: verify the coordinates correspond to the road damage.';
    window.RoadMaps.syncReport();
  };
  window.RoadMaps.onPick=(lat,lon)=>{
    if(!draft || saving || gpsPending)return false;
    gpsVersion++;location=null;el('reportConsent').checked=false;
    el('reportLat').value=lat.toFixed(6);el('reportLon').value=lon.toFixed(6);
    el('reportLocationInfo').textContent='Location adjusted on map. Saved as manually confirmed coordinates, not measured GPS accuracy. Confirm the road location before saving.';
    return true;
  };
  el('reportForm').onsubmit=async event=>{
    event.preventDefault();
    if(!draft || saving || gpsPending || !el('reportForm').reportValidity())return;
    const lat=el('reportLat').valueAsNumber, lon=el('reportLon').valueAsNumber;
    if(!Number.isFinite(lat)||!Number.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180){status('Invalid coordinates.');return;}
    const body={submission_id:draft.submission_id,report_token:draft.report_token,source:draft.type,detection_count:draft.count,max_confidence:draft.confidence,
      detected_at:draft.detected_at,latitude:lat,longitude:lon,
      location_source:location?'device':'manual',accuracy_m:location?.accuracy??null,
      location_captured_at:location?new Date(location.timestamp).toISOString():null,
      notes:el('reportNotes').value,consent:el('reportConsent').checked,
      evidence_jpeg:draft.evidence?.split(',')[1]??null};
    saving=true;
    window.RoadMaps.closeReport();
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
