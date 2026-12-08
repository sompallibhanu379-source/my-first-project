const $=id=>document.getElementById(id);
let stream=null, cameraTimer=null, busy=false;
async function refreshStatus(){
  try{const r=await fetch('/api/status');const s=await r.json();$('serverStatus').textContent=s.ok?'Model ready':'Model unavailable';$('modelType').textContent=s.model_type||'Unavailable';
    if(s.ok&&!s.custom_trained){$('modelNotice').textContent='DEMO MODE: '+s.message+' Generic COCO weights are not a pothole-trained model. Upload inference is connected, but use the RDD2022-trained checkpoint for your assessed project.';$('modelNotice').classList.remove('hidden')}
    if(s.ok&&s.custom_trained){$('modelNotice').classList.add('hidden')}
  }catch(e){$('serverStatus').textContent='Server offline';$('modelType').textContent='Not connected'}
}
refreshStatus();
document.querySelectorAll('.tab').forEach(b=>b.onclick=()=>{document.querySelectorAll('.tab').forEach(x=>x.classList.toggle('active',x===b));$('imagePane').classList.toggle('hidden',b.dataset.tab!=='image');$('videoPane').classList.toggle('hidden',b.dataset.tab!=='video');$('result').classList.add('hidden')});
$('chooseImage').onclick=()=>$('imageInput').click();$('chooseVideo').onclick=()=>$('videoInput').click();
function showProgress(on){$('progress').classList.toggle('hidden',!on)}
function displayDetections(dets){$('detectionList').innerHTML=dets.length?dets.map((d,i)=>`<div class="detrow"><span>#${i+1} ${d.class} · ${(d.confidence*100).toFixed(1)}% confidence</span><span>${d.visual_area_percent}% image area</span></div>`).join(''):'No objects detected at current confidence threshold.'}
$('imageInput').onchange=async e=>{const f=e.target.files[0];if(!f)return;window.RoadReports?.resetUpload();showProgress(true);$('result').classList.add('hidden');try{const fd=new FormData();fd.append('file',f);const r=await fetch('/api/detect/image',{method:'POST',body:fd});const j=await r.json();if(!r.ok)throw Error(j.detail||'Detection failed');$('result').classList.remove('hidden');$('resultTitle').textContent=f.name;$('resultImage').src=j.image_url;$('resultImage').classList.remove('hidden');$('resultVideo').classList.add('hidden');$('count').textContent=j.count;$('latency').textContent=j.latency_ms+' ms';$('fps').textContent=j.fps;$('lastScan').textContent=new Date().toLocaleTimeString();displayDetections(j.detections);window.RoadReports?.setUpload('image', j);if(j.note){$('resultBadge').textContent='DEMO MODEL';$('resultBadge').classList.remove('green')}else{$('resultBadge').textContent='CUSTOM MODEL';$('resultBadge').classList.add('green')}}catch(err){alert(err.message)}finally{showProgress(false);e.target.value=''}};
$('videoInput').onchange=async e=>{const f=e.target.files[0];if(!f)return;window.RoadReports?.resetUpload();showProgress(true);$('result').classList.add('hidden');try{const fd=new FormData();fd.append('file',f);const r=await fetch('/api/detect/video',{method:'POST',body:fd});const j=await r.json();if(!r.ok)throw Error(j.detail||'Video processing failed');$('result').classList.remove('hidden');$('resultTitle').textContent=f.name;$('resultVideo').src=j.video_url;$('resultVideo').classList.remove('hidden');$('resultImage').classList.add('hidden');$('count').textContent=j.detections_total;$('latency').textContent=j.avg_inference_ms+' ms/frame';$('fps').textContent=j.inference_fps;$('lastScan').textContent=new Date().toLocaleTimeString();$('detectionList').textContent=`Processed ${j.frames_processed} frames. Total frame-level detections: ${j.detections_total}.`;$('resultBadge').textContent=j.model_type==='custom'?'CUSTOM MODEL':'DEMO MODEL';window.RoadReports?.setUpload('video', j)}catch(err){alert(err.message)}finally{showProgress(false);e.target.value=''}};
// Live camera: one sampled request at a time, no microphone, explicit consent.
let cameraGeneration = 0;
let frameRequest = null;
function stopCamera(message = 'Camera is off') {
  cameraGeneration++;
  window.RoadReports?.stopAuto();
  window.RoadReports?.setLive(null);
  clearTimeout(cameraTimer);
  cameraTimer = null;
  if (frameRequest) frameRequest.abort();
  frameRequest = null;
  if (stream) stream.getTracks().forEach(t => t.stop());
  stream = null;
  $('camera').srcObject = null;
  $('cameraResult').removeAttribute('src');
  $('cameraResult').classList.add('hidden');
  $('camera').classList.add('hidden');
  $('cameraPlaceholder').classList.remove('hidden');
  $('startCamera').disabled = false;
  $('stopCamera').disabled = true;
  $('cameraStatus').textContent = message;
}
$('startCamera').onclick = async () => {
  if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
    $('cameraStatus').textContent = 'Camera requires HTTPS or localhost.';
    return;
  }
  if (!$('cameraConsent').checked) {
    $('cameraStatus').textContent = 'Please read and accept the camera notice first.';
    return;
  }
  const generation = ++cameraGeneration;
  $('startCamera').disabled = true;
  $('stopCamera').disabled = false;
  $('cameraStatus').textContent = 'Requesting camera permission...';
  try {
    const media = await navigator.mediaDevices.getUserMedia({
      video: {facingMode: {ideal: 'environment'}, width: {ideal: 640}, height: {ideal: 480}},
      audio: false
    });
    if (generation !== cameraGeneration) {
      media.getTracks().forEach(t => t.stop());
      return;
    }
    stream = media;
    const video = $('camera');
    video.srcObject = media;
    video.classList.remove('hidden');
    video.style.transform = 'none';
    $('cameraPlaceholder').classList.add('hidden');
    await video.play();
    if (generation !== cameraGeneration) return;
    $('cameraStatus').textContent = 'Camera active — sampling frames';
    media.getVideoTracks().forEach(t => t.addEventListener('ended', () => {
      if (generation === cameraGeneration) stopCamera('Camera disconnected.');
    }));
    sendFrame(generation);
  } catch (error) {
    if (generation === cameraGeneration) stopCamera('Camera unavailable: ' + error.message);
  }
};
async function sendFrame(generation) {
  if (!stream || generation !== cameraGeneration) return;
  const video = $('camera');
  try {
    if (video.videoWidth && video.videoHeight) {
      const canvas = document.createElement('canvas');
      const scale = Math.min(1, 640 / Math.max(video.videoWidth, video.videoHeight));
      canvas.width = Math.max(1, Math.round(video.videoWidth * scale));
      canvas.height = Math.max(1, Math.round(video.videoHeight * scale));
      const capturedAt = new Date().toISOString();
      canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
      const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', .72));
      if (!blob || generation !== cameraGeneration) return;
      const fd = new FormData();
      fd.append('file', blob, 'camera.jpg');
      const controller = new AbortController();
      frameRequest = controller;
      const timeout = setTimeout(() => controller.abort(), 20000);
      try {
        const response = await fetch('/api/detect/frame?confidence=' + encodeURIComponent($('liveConfidence').value), {
          method: 'POST', body: fd, signal: controller.signal
        });
        const data = await response.json();
        if (generation !== cameraGeneration) return;
        if (!response.ok) throw new Error(data.detail || 'Inference failed');
        if (data.model_type !== 'custom') throw new Error('Custom pothole model required');
        $('cameraResult').src = 'data:image/jpeg;base64,' + data.image_base64;
        $('cameraResult').classList.remove('hidden');
        window.RoadReports?.setLive(data,capturedAt);
        $('cameraStatus').textContent = data.count + ' detections in sampled frame · ' + data.latency_ms + ' ms inference';
      } finally {
        clearTimeout(timeout);
        if (frameRequest === controller) frameRequest = null;
      }
    }
  } catch (error) {
    if (generation === cameraGeneration) {
      $('cameraResult').classList.add('hidden');
      window.RoadReports?.setLive(null);
      $('cameraStatus').textContent = 'Frame processing failed; retrying. ' + error.message;
    }
  } finally {
    if (stream && generation === cameraGeneration) cameraTimer = setTimeout(() => sendFrame(generation), 1000);
  }
}
$('liveConfidence').oninput = () => {
  $('liveConfidenceValue').textContent = Number($('liveConfidence').value).toFixed(2);
};
$('stopCamera').onclick = () => stopCamera();
$('cameraConsent').onchange = () => { if (!$('cameraConsent').checked) stopCamera(); };
document.addEventListener('visibilitychange', () => { if (document.hidden && stream) stopCamera('Camera stopped when page was hidden.'); });
window.addEventListener('pagehide', () => stopCamera());

// One-shot location, held in page memory only.
let locationGeneration = 0;
let capturedLocation = null;
function clearLocation(message = 'No location captured.') {
  locationGeneration++;
  capturedLocation = null;
  for (const id of ['gpsLat','gpsLon','gpsAccuracy','gpsTime']) $(id).textContent = '';
  $('gpsMapLink').removeAttribute('href');
  $('gpsDetails').classList.add('hidden');
  $('captureLocation').disabled = false;
  $('clearLocation').disabled = true;
  $('gpsStatus').textContent = message;
}
$('clearLocation').onclick = () => clearLocation();
$('captureLocation').onclick = () => {
  clearLocation();
  if (!window.isSecureContext || !navigator.geolocation) {
    $('gpsStatus').textContent = 'Location requires a supported browser on HTTPS or localhost.';
    return;
  }
  const generation = locationGeneration;
  $('captureLocation').disabled = true;
  $('clearLocation').disabled = false;
  $('gpsStatus').textContent = 'Requesting location permission...';
  navigator.geolocation.getCurrentPosition(position => {
    if (generation !== locationGeneration) return;
    const {latitude, longitude, accuracy} = position.coords;
    if (![latitude, longitude, accuracy].every(Number.isFinite) || Math.abs(latitude)>90 || Math.abs(longitude)>180 || accuracy<0) {
      clearLocation('Invalid location returned. Try again.');
      return;
    }
    capturedLocation = {latitude, longitude, accuracy, timestamp: position.timestamp};
    $('gpsLat').textContent = latitude.toFixed(6);
    $('gpsLon').textContent = longitude.toFixed(6);
    $('gpsAccuracy').textContent = Math.round(accuracy) + ' m';
    $('gpsTime').textContent = new Date(position.timestamp).toLocaleString();
    const lat = latitude.toFixed(6), lon = longitude.toFixed(6);
    $('gpsMapLink').href = 'https://www.openstreetmap.org/?mlat='+lat+'&mlon='+lon+'#map=16/'+lat+'/'+lon;
    $('gpsDetails').classList.remove('hidden');
    $('captureLocation').disabled = false;
    $('gpsStatus').textContent = 'Location captured. Verify it before reporting.';
  }, error => {
    if (generation !== locationGeneration) return;
    clearLocation(({1:'Location permission denied.',2:'Location unavailable.',3:'Location request timed out.'})[error.code] || 'Location capture failed.');
  }, {enableHighAccuracy:true, timeout:15000, maximumAge:0});
};
window.addEventListener('pagehide', () => clearLocation());
