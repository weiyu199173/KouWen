// Keep the four pre-existing native visual preferences exactly separate from
// a local clarification speech preference; no device or provider authority.
export const DEFAULT_APPEARANCE=Object.freeze({translucency:85,intensity:100,reduce:false,follow:true})
// Separate private product preferences. Enabled is effective only under
// the explicitly enabled native Root clarification reader, the mounted
// official read-aloud bundle and current actual provider; never opens audio.
export const DEFAULT_CLARIFICATION_SPEECH=Object.freeze({enabled:true,voice:'tide',mode:'system',systemVoice:'default',rate:0})
export const DEFAULT_SETTINGS=Object.freeze({...DEFAULT_APPEARANCE,clarificationReadAloud:true,clarificationVoice:'tide',clarificationMode:'system',systemSpeechVoice:'default',systemSpeechRate:50})
export function clarificationSpeechValue(v){
  if(!v||typeof v!=='object'||Array.isArray(v)||Object.keys(v).length!==5||
    typeof v.enabled!=='boolean'||!['tide','stella'].includes(v.voice)||!['system','cloud','off'].includes(v.mode)||
    !['default','male1','female1'].includes(v.systemVoice)||!Number.isSafeInteger(v.rate)||v.rate< -100||v.rate>100)return null
  const mode=v.enabled?v.mode:'off'
  return Object.freeze({enabled:mode!=='off',voice:v.voice,mode,systemVoice:v.systemVoice,rate:v.rate})
}
export function createClarificationSpeechSource(config){
  let current=null,revision=0,closed=false
  const listeners=new Set()
  function refresh(){
    if(closed)return
    let next=null
    try{next=clarificationSpeechValue({enabled:config.clarificationReadAloud.get(),voice:config.clarificationVoice.get(),
      mode:config.clarificationMode?.get()??'system',systemVoice:config.systemSpeechVoice?.get()??'default',rate:((config.systemSpeechRate?.get()??50)-50)*2})}catch{}
    if(JSON.stringify(current?.value??null)===JSON.stringify(next))return
    revision++;current=next===null?null:Object.freeze({revision,value:next})
    for(const listener of [...listeners])try{listener()}catch{}
  }
  function close(){if(closed)return;closed=true;current=null;for(const listener of [...listeners])try{listener()}catch{}listeners.clear()}
  const view=Object.freeze({getSnapshot:()=>current,subscribe(listener){
    if(closed||typeof listener!=='function')return()=>{}
    listeners.add(listener);return()=>listeners.delete(listener)
  }})
  refresh();return Object.freeze({view,refresh,close})
}

const fields=Object.keys(DEFAULT_APPEARANCE)
export function appearanceValue(v){
  if(!v||typeof v!=='object'||Array.isArray(v)||Object.keys(v).length!==fields.length||
    fields.some(k=>!Object.hasOwn(v,k))||
    !Number.isSafeInteger(v.translucency)||v.translucency<0||v.translucency>100||
    !Number.isSafeInteger(v.intensity)||v.intensity<35||v.intensity>145||
    typeof v.reduce!=='boolean'||typeof v.follow!=='boolean')return null
  return Object.freeze(Object.fromEntries(fields.map(k=>[k,v[k]])))
}

// Official volatile schema factory; pure tests can check the accepted value
// projection without installing the actual third-party runtime.
export function appearanceConfig(z){
  return z.object({
    translucency:z.natural().min(0).max(100).default(85).volatile(),
    intensity:z.natural().min(35).max(145).default(100).volatile(),
    reduce:z.boolean().default(false).volatile(),
    follow:z.boolean().default(true).volatile(),
    clarificationReadAloud:z.boolean().default(true).volatile(),
    clarificationVoice:z.union(['tide','stella'].map(x=>z.const(x))).default('tide').volatile(),
    clarificationMode:z.union(['system','cloud','off'].map(x=>z.const(x))).default('system').volatile(),
    systemSpeechVoice:z.union(['default','male1','female1'].map(x=>z.const(x))).default('default').volatile(),
    systemSpeechRate:z.natural().min(0).max(100).default(50).volatile(),
  })
}

// Read only the plugin's own accepted, schema-resolved live references.
// No arbitrary settings describe, no old pet storage migration or permissions.
// The consumer that eventually synchronizes the actual ball is NOT installed.
export function createAppearanceSource(config){
  let current=null,revision=0,closed=false
  const listeners=new Set()
  function refresh(){
    if(closed)return
    let next=null
    try{next=appearanceValue(Object.fromEntries(fields.map(k=>[k,config[k].get()])))}
    catch{}
    if(JSON.stringify(current?.value??null)===JSON.stringify(next))return
    revision++
    current=next===null?null:Object.freeze({revision,value:next})
    for(const listener of [...listeners])try{listener()}catch{}
  }
  function close(){
    if(closed)return
    closed=true;current=null
    for(const listener of [...listeners])try{listener()}catch{}
    listeners.clear()
  }
  const view=Object.freeze({getSnapshot:()=>current,subscribe(listener){
    if(closed||typeof listener!=='function')return()=>{}
    listeners.add(listener);return()=>listeners.delete(listener)
  }})
  refresh()
  return Object.freeze({view,refresh,close})
}
