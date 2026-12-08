// Browser coordinate validation, shared by manual and automatic reporting.
(function(root){
  function validate(position,{review=false,now=Date.now()}={}){
    const {latitude,longitude,accuracy}=position.coords||{};
    if(!Number.isFinite(latitude)||Math.abs(latitude)>90||!Number.isFinite(longitude)||Math.abs(longitude)>180)throw Error('Browser returned invalid latitude or longitude.');
    if(!Number.isFinite(accuracy)||accuracy<0||accuracy>50000000)throw Error('Browser returned invalid location accuracy.');
    let timestamp=typeof position.timestamp==='number'?position.timestamp:NaN;
    // The standard uses epoch milliseconds; accommodate plausible epoch seconds without fabricating time.
    if(timestamp>=1e9&&timestamp<1e10)timestamp*=1000;
    if(!Number.isFinite(timestamp)||timestamp<946684800000||timestamp>now+30000)timestamp=null;
    const stale=timestamp===null||Math.abs(now-timestamp)>30000;
    if(!review&&stale)throw Error('Browser returned an older or unreliable location. Automatic reports require a fresh fix; retry or use a manually reviewed report.');
    return {latitude,longitude,accuracy,timestamp,stale};
  }
  const api={validate};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.RoadLocation=api;
})(typeof window!=='undefined'?window:globalThis);
