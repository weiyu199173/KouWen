'use strict';
// Execute the actual shipped 19-layer renderer with software drawing stubs.
// Assertions are actual pose/width/alpha/rAF results, not screenshot pixels,
// GPU FPS, or the physical/native compositor. No device/network involved.
const assert=require('node:assert/strict'),test=require('node:test'),vm=require('node:vm'),
 fs=require('node:fs'),path=require('node:path');
const read=p=>fs.readFileSync(path.join(__dirname,'../web',p),'utf8');
const {Rig,render}=require('../web/horizon.js').KWLight;
test('final Horizon emits distinct listening and idle optical frames in every approved palette',()=>{
  for(const palette of ['black','white','silver','inferno']){
    const idle=new Rig('idle'), listen=new Rig('listen');
    for(let i=0;i<24;i++){idle.step(1/24);listen.step(1/24)}
    const a=render(110,88,idle.step(.04),undefined,palette),b=render(110,88,listen.step(.04),undefined,palette);
    assert.ok(a.some((v,i)=>v!==b[i]),palette);
    const rig=new Rig('listen');assert.deepEqual(rig.step(.04,true),rig.step(2,true));
    for(let i=0;i<110;i++){assert.equal(b[i*4+3],0);assert.equal(b[((87*110)+i)*4+3],0)}
  }
});
test('caption CSS bounds only original voice readout and preserves independent native hit nodes',()=>{
  const css=read('pet-interaction.css'),support=read('visual-refresh.css'),html=read('index.html');
  assert.match(css,/#voice-card\[data-local-caption=true\]\{[^}]*max-width:min\(324px,100%\)[^}]*font-size:16px[^}]*pointer-events:none/);
  assert.match(css,/#voice-card\[data-local-caption=true\] #voice-card-text\{[^}]*-webkit-line-clamp:5/);
  assert.match(css,/#dock:has\(#task-briefs:not\(\[hidden\]\)\) #voice-card\[data-local-caption=true\] #voice-card-text\{-webkit-line-clamp:2/);
  assert.match(support,/\[data-voice-attention=listening\]\) #small-label \{[^}]*font-size:13px/);
  assert.equal((html.match(/id="voice-card"/g)||[]).length,1);
  assert.equal((html.match(/id="task-briefs"/g)||[]).length,1);
  assert.match(support,/#reference-canvas \{[^}]*pointer-events:none!important/);
  const native=fs.readFileSync(path.join(__dirname,'../../native/macos_overlay.py'),'utf8');
  assert.match(native,/const rects = \['summon','panel','reminder','pet-keyboard','voice','pet-tasks','stop'\]/);
  assert.match(native,/querySelectorAll\('#task-briefs > \.pet-brief'\)\)\.slice\(0,3\)/);
});
