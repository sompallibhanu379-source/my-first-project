(() => {
  const el=()=>document.getElementById('reportAnalytics');
  function node(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
  function panel(title){const p=node('article',undefined,'stat');p.append(node('h4',title));return p;}
  function bar(parent,label,n,max){const line=node('div',undefined,'analytics-line');line.append(node('span',label),node('b',String(n)));const meter=node('div',undefined,'analytics-track'),fill=node('div',undefined,'analytics-fill');fill.style.width=(max?Math.min(100,n/max*100):0)+'%';meter.append(fill);parent.append(line,meter);}
  function render(data){
    const rows=data.reports, counts=data.counts, status=panel('All report statuses'),source=panel('Displayed report sources'),trend=panel('Displayed reports · last 7 UTC days');
    for(const [key,label] of [['pending','Pending'],['reviewed','Reviewed'],['repair_reported','Repair reported']])bar(status,label,counts[key],counts.total);
    for(const key of ['image','video','live'])bar(source,key,rows.filter(r=>r.source===key).length,rows.length);
    const scores=rows.map(r=>r.max_confidence).filter(Number.isFinite);
    source.append(node('p',scores.length?'Mean of '+scores.length+' available report maximum-confidence scores: '+(100*scores.reduce((a,b)=>a+b,0)/scores.length).toFixed(1)+'%':'No confidence scores available.','muted'));
    const days=[];const now=new Date();now.setUTCHours(0,0,0,0);
    for(let i=6;i>=0;i--)days.push(new Date(now.getTime()-i*86400000).toISOString().slice(0,10));
    const dayCounts=days.map(day=>rows.filter(r=>{const t=new Date(r.created_at);return Number.isFinite(t.getTime())&&t.toISOString().slice(0,10)===day;}).length);
    days.forEach((day,i)=>bar(trend,day.slice(5),dayCounts[i],Math.max(...dayCounts,1)));
    el().replaceChildren(status,source,trend);
  }
  window.RoadAnalytics={render,clear:()=>el().replaceChildren()};
})();
