// User-reviewed local reports. No automatic saving or location inference.
(() => {
  const el = id => document.getElementById(id);
  let upload = null, live = null, draft = null, location = null, draftVersion = 0;
  let saving = false;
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
    setLive(data) { live = data ? candidate('live',data) : null; el('reportLive').disabled = !live; }
  };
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
    status('Saving report to the local database...');
    try{
      const response=await fetch('/api/reports',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
      const data=await response.json();
      if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:'Report rejected. Check fields.');
      clearDraft();
      status('Saved locally. Report ID: '+data.id+' · Status: pending review.');
    }catch(error){status('Could not save report: '+error.message);}
    finally{saving=false;controls.forEach(x=>x.disabled=false);}
  };
})();
