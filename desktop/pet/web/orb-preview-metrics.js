// Loaded only in the expressly selected, read-only local visual preview.
(()=>{
  const root=document.documentElement, start=performance.now();
  let status='loading',renderer='none',webgl2=false,draws=0,callbacks=0;
  function snapshot(){
    return Object.freeze({schema:1,status,renderer,webgl2,draws,callbacks,
      elapsedMs:Math.max(0,Math.min(3600000,Math.floor(performance.now()-start)))});
  }
  window.XukongThreeOrbMetrics=Object.freeze({snapshot});
  window.__kwOrbPreviewMetrics=Object.freeze({
    callback(){callbacks=Math.min(10000000,callbacks+1)},
    layerDraw(){draws=Math.min(10000000,draws+1);if(status==='loading'){renderer='canvas2d';status='ready';}},
    threeDraw(){draws=Math.min(10000000,draws+1);renderer='hardware';status='ready';webgl2=true},
    fallback(kind){renderer=['software','unknown'].includes(kind)?kind:'unknown';status='fallback';webgl2=false}
  });
  // Optional bounded measurement: two fixed local aggregates, no images,
  // typed text, GL vendor string, private config, or persistent history.
  const warm=Number(root.dataset.orbWarm), sample=Number(root.dataset.orbSample);
  const ticket=location.hash.slice(1);
  if(!Number.isSafeInteger(warm)||warm<5||warm>180||!Number.isSafeInteger(sample)||sample<5||sample>180||
    !/^[A-Za-z0-9_-]{43}$/.test(ticket))return;
  const send=stage=>{void fetch('/api/qa-orb-metrics',{method:'POST',credentials:'omit',cache:'no-store',
    headers:{'Content-Type':'application/json','X-Xukong-Key':ticket},
    body:JSON.stringify({stage,...snapshot()})}).catch(()=>{});};
  setTimeout(()=>send('baseline'),warm*1000);
  setTimeout(()=>send('final'),(warm+sample)*1000);
})();
