// Loaded only in an explicitly selected local renderer. Measurement
// and authored demonstration stay exclusive to the read-only QA page.
(()=>{
  const root=document.documentElement, start=performance.now();
  const paired=root.dataset.orbRuntime==='paired';
  const highRequested=root.dataset.orbQuality==='high';
  let status='loading',renderer='none',webgl2=false,draws=0,callbacks=0,quality='high';
  function snapshot(){
    return Object.freeze({schema:1,status,renderer,webgl2,draws,callbacks,
      elapsedMs:Math.max(0,Math.min(3600000,Math.floor(performance.now()-start))),
      ...(highRequested?{qualityEffective:status==='ready'&&renderer==='hardware'?quality:'unknown'}:{})});
  }
  window.XukongThreeOrbMetrics=Object.freeze({snapshot});
  window.__kwOrbPreviewMetrics=Object.freeze({
    callback(){callbacks=Math.min(10000000,callbacks+1)},
    layerDraw(){draws=Math.min(10000000,draws+1);if(status==='loading'){renderer='canvas2d';status='ready';}},
    threeDraw(){draws=Math.min(10000000,draws+1);renderer='hardware';status='ready';webgl2=true},
    quality(value){if(highRequested&&value==='balanced')quality='balanced'},
    fallback(kind){renderer=['software','unknown'].includes(kind)?kind:'unknown';status='fallback';webgl2=false}
  });
  // Exactly one explicit visual startup. There is no second renderer
  // while the locally served import is pending. Import failure has no
  // GL owner; an initialized module must retire its own GL before asking
  // this private one-shot callback for the original WebP renderer.
  if(root.dataset.orbPreview==='three'){
    let fallbackStarted=false;
    function restoreLayer(kind){
      if(fallbackStarted)return;
      fallbackStarted=true;
      window.__kwOrbPreviewMetrics.fallback(kind);
      const orb=document.getElementById('summon');
      const canvas=document.getElementById('reference-canvas');
      const demoLabel=document.getElementById('orb-motion-demo-label');
      if(demoLabel)demoLabel.textContent='演示不可用';
      if(!orb||!canvas)return;
      const fresh=canvas.cloneNode(false);fresh.hidden=true;
      canvas.replaceWith(fresh);
      delete orb.dataset.referencePose;
      if(paired){
        // Actual P7 fallback restores the normal WebP geometry as well as
        // its exclusive painter. Never leave the larger experiment hit.
        delete root.dataset.orbPreview;delete root.dataset.orbRuntime;
        delete root.dataset.orbPalette;delete root.dataset.orbOpticalEdge;delete root.dataset.orbQuality;
      }
      orb.dataset.threeFallback='true';
      orb.querySelector('.orb-fallback')?.removeAttribute('hidden');
      const script=document.createElement('script');script.src='/layered-orb.js';
      document.head.appendChild(script);
    }
    void import('/three-orb-preview.mjs').then(module=>{
      if(typeof module.initializeThreeOrbPreview!=='function'){restoreLayer('unknown');return;}
      module.initializeThreeOrbPreview(window.__kwOrbPreviewMetrics,restoreLayer);
    },()=>restoreLayer('unknown'));
  }
  // Optional bounded measurement: two fixed local aggregates, no images,
  // typed text, GL vendor string, private config, or persistent history.
  if(paired)return; // no QA metric submission or ticket access on P7.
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
