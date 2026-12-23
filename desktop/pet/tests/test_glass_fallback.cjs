'use strict';
// Structural checks and solid base contrast only; no browser renderer or hit test.
const assert=require('node:assert/strict');
const fs=require('node:fs'), path=require('node:path');
const test=require('node:test');
const read=n=>fs.readFileSync(path.join(__dirname,'../web',n),'utf8');
const css=read('window-glass.css');
const support='@supports ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px)))';
const norm=s=>s.replace(/\s+/g,'');
function ruleBody(text,header){
  const start=text.indexOf(header);
  assert.ok(start>=0,'missing rule: '+header);
  const block=text.indexOf('{',start+header.length);
  const end=text.indexOf('}',block+1);
  return text.slice(block+1,end);
}
const declaration=(rule,key)=>rule.match(new RegExp('--glass-'+key+':([^;]+)'))?.[1];
function luminance(rgb){
  const linear=n=>n/255<=.04045?n/255/12.92:((n/255+.055)/1.055)**2.4;
  return .2126*linear(rgb[0])+.7152*linear(rgb[1])+.0722*linear(rgb[2]);
}
const rgb=hex=>hex.slice(1).match(/../g).map(x=>parseInt(x,16));

test('the last glass stylesheet is opaque without either backdrop filter and preserves approved translucency when supported',()=>{
  const html=read('index.html'), ordered=[...html.matchAll(/href="([^"]+\.css)"/g)].map(m=>m[1]);
  assert.equal(ordered.at(-1),'window-glass.css');
  const base=norm(ruleBody(css,'#panel,#reminder '));
  assert.match(base,/background:linear-gradient\([^)]+(?:\)[^;]+)*?,rgb\(var\(--glass-palette\)\);/);
  assert.doesNotMatch(base,/background[^;]*--glass-tint/);
  const at=css.indexOf(support);
  assert.ok(at>=0,'missing enhancement feature query');
  assert.match(norm(ruleBody(css.slice(at+support.length),'#panel,#reminder')),
    /^background-color:rgb\(var\(--glass-palette\)\/var\(--glass-tint\)\);$/);
  const js=norm(read('pet.js'));
  assert.ok(js.includes("!CSS.supports('backdrop-filter','blur(1px)')&&!CSS.supports('-webkit-backdrop-filter','blur(1px)')"));
  assert.ok(css.indexOf('@media(prefers-reduced-transparency:reduce)')>at);
  assert.ok(css.indexOf('@media(forced-colors:active)')>at);
});

test('the opaque base uses existing warm text and supports the existing dark palette',()=>{
  const light=ruleBody(css,'#panel,#reminder ');
  const dark=ruleBody(css,'html[data-glass-scene=night] :is(#panel,#reminder)');
  for(const [theme,rule] of [['light',light],['night',dark]]){
    const base=declaration(rule,'palette').trim().split(/\s+/).map(Number);
    const ink=rgb(declaration(rule,'ink').trim());
    const c=[luminance(base),luminance(ink)].sort((a,b)=>b-a);
    assert.ok((c[0]+.05)/(c[1]+.05)>=4.5,theme+' text on the solid base');
  }
});

test('the genuine task Stop is now the single independent dock control, not in scrollable content or affected by the fallback',()=>{
  const base=read('pet.css'), html=read('index.html');
  assert.match(html,/<div id="pet-shortcuts"[^>]*>[\s\S]*?<button id="stop"[^>]*aria-label="停止任务"/);
  assert.equal((html.match(/id="stop"/g)||[]).length,1);
  assert.match(read('pet-interaction.css'),/#pet-shortcuts\s*\{[^}]*pointer-events:none/);
  assert.match(norm(ruleBody(base,'#panel-controls')),/^flex:none;display:grid;/);
  assert.match(base,/#panel-scroll\s*\{[^}]*min-height:0;overflow:auto/);
  assert.match(base,/@media\(max-height:350px\),\(max-width:330px\)\s*\{/);
  assert.match(read('pearl-components.css'),/#panel button:focus-visible/);
  const enhancement=css.indexOf(support);
  assert.ok(enhancement>=0);
  assert.doesNotMatch(css.slice(enhancement,css.indexOf('#panel::before',enhancement)),
    /overflow|pointer-events|focus|#stop|display/);
});
