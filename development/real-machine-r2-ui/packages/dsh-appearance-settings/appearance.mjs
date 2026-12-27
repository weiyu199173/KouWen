// Only local renderer appearance preferences, including subject size. No
// authority, route, model, microphone, screen, input, files or credential.
export const DEFAULT_APPEARANCE=Object.freeze({translucency:85,intensity:100,reduce:false,follow:true,size:100,flow:100,range:100,rate:100})
const fields=Object.keys(DEFAULT_APPEARANCE)
const optional={size:[65,135],flow:[0,350],range:[0,180],rate:[50,150]}
export function appearanceValue(v){
  if(!v||typeof v!=='object'||Array.isArray(v)||Object.keys(v).some(k=>!fields.includes(k))||
    fields.some(k=>!Object.hasOwn(optional,k)&&!Object.hasOwn(v,k))||
    !Number.isSafeInteger(v.translucency)||v.translucency<0||v.translucency>100||
    !Number.isSafeInteger(v.intensity)||v.intensity<35||v.intensity>145||
    typeof v.reduce!=='boolean'||typeof v.follow!=='boolean'||
    Object.entries(optional).some(([k,[lo,hi]])=>Object.hasOwn(v,k)&&(!Number.isSafeInteger(v[k])||v[k]<lo||v[k]>hi)))return null
  return Object.freeze(Object.fromEntries(fields.map(k=>[k,v[k]??DEFAULT_APPEARANCE[k]])))
}

// Official volatile schema factory; pure tests can check the accepted value
// projection without installing the actual third-party runtime.
export function appearanceConfig(z){
  return z.object({
    translucency:z.natural().min(0).max(100).default(85).volatile(),
    intensity:z.natural().min(35).max(145).default(100).volatile(),
    reduce:z.boolean().default(false).volatile(),
    follow:z.boolean().default(true).volatile(),
    size:z.natural().min(65).max(135).default(100).volatile(),
    flow:z.natural().min(0).max(350).default(100).volatile(),
    range:z.natural().min(0).max(180).default(100).volatile(),
    rate:z.natural().min(50).max(150).default(100).volatile(),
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
