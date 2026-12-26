// MIT. Private lightweight public lookup through the existing official ctx.web.
// No provider registration/credentials, HTTP client, Agent or Session.
const text=s=>typeof s==='string'&&s.isWellFormed()&&s.trim()===s&&s.length>0&&!/[\u0000-\u001f\u007f]/u.test(s)
const raw=x=>x?.[Symbol.for('cordis.original')]??x
const exact=(x,keys)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===keys.length&&keys.every(k=>Object.hasOwn(x,k))
const hex=(s,n)=>typeof s==='string'&&new RegExp('^[a-f0-9]{'+n+'}$').test(s)
const fixed=status=>Object.freeze({kind:'root-web-result',status})
const bound=(s,n)=>typeof s==='string'&&s.isWellFormed()?Array.from(s.replace(/[\u0000-\u001f\u007f]/gu,' ').trim()).slice(0,n).join(''):''
const selected=s=>{try{const v=s.currentSelection();return typeof v?.provider==='string'&&v.provider&&typeof v?.model==='string'&&v.model?{provider:v.provider,model:v.model,reasoningEffort:v.reasoningEffort??null}:null}catch{return null}}
const same=(a,b)=>a&&b&&a.provider===b.provider&&a.model===b.model&&a.reasoningEffort===b.reasoningEffort
export function publicSourceURL(s){
  try{
    if(!text(s)||Buffer.byteLength(s)>2048)return false
    const u=new URL(s),h=u.hostname.toLowerCase()
    if(!['http:','https:'].includes(u.protocol)||u.username||u.password||!h||h==='localhost'||h.endsWith('.localhost')||h.endsWith('.local')||
       /^127\.|^10\.|^192\.168\.|^169\.254\.|^172\.(?:1[6-9]|2\d|3[01])\.|^0\.|^\[?::/u.test(h))return false
    if([...u.searchParams.keys()].some(x=>/^(?:token|access_token|api_key|apikey|password|auth|authorization|signature|sig|credential|secret)$/iu.test(x)))return false
    return true
  }catch{return false}
}
export function normalizeRootWebResult(r){
  if(!r||typeof r.truncated!=='boolean'||!Array.isArray(r.sources))return null
  const sources=[],seen=new Set()
  for(const src of r.sources.slice(0,10)){
    if(!src||!publicSourceURL(src.url)||seen.has(src.url))continue
    seen.add(src.url);const row={url:src.url}
    for(const [k,n] of [['title',240],['snippet',800],['summary',800],['publishedAt',64]]){
      const v=bound(src[k],n);if(v)row[k]=v
    }
    sources.push(Object.freeze(row))
  }
  if(!sources.length)return fixed('empty')
  const content=bound(r.content,8192)
  return Object.freeze({kind:'root-web-result',status:'completed',sources:Object.freeze(sources),truncated:r.truncated||r.sources.length>10,...content?{content}:{}})
}
export function createIndependentRootWeb(ctx,{owner,verifyCurrentQuery,current}={}){
  if(!owner||typeof verifyCurrentQuery!=='function'||typeof current!=='function')return null
  let web,defaults
  try{web=ctx.get('web');defaults=ctx.get('agentDefaultModel')}catch{return null}
  if(typeof web?.search!=='function'||typeof web?.searchReady!=='function'||typeof web?.listProviders!=='function'||typeof defaults?.currentSelection!=='function')return null
  let closed=false;const spent=new Set(),active=new Set()
  const available=()=>{
    try{return !closed&&raw(ctx.get('web'))===raw(web)&&raw(ctx.get('agentDefaultModel'))===raw(defaults)&&
      !!selected(defaults)&&web.listProviders()?.search?.length>0}catch{return false}
  }
  async function run(who,query,route,signal){
    if(who!==owner||!available()||!signal||signal.aborted||!exact(query,['requestId','query'])||
       !hex(query.requestId,24)||!text(query.query)||Buffer.byteLength(query.query)>8000||spent.has(query.requestId)||!same(route,selected(defaults)))return fixed('not_admitted')
    const local=new AbortController(),combined=AbortSignal.any([signal,local.signal]),frozen=JSON.stringify(query)
    const live=()=>{try{return available()&&!combined.aborted&&JSON.stringify(query)===frozen&&
      same(route,selected(defaults))&&verifyCurrentQuery(query)===true&&current(query)===true}catch{return false}}
    if(!live())return fixed('not_admitted')
    spent.add(query.requestId);active.add(local);let entered=false
    try{
      // The official readiness API is credential-only, not proof of an
      // available provider or network. It returns true on selection failure.
      if(await web.searchReady(route.provider)!==true||!live())return fixed('not_admitted')
      entered=true
      const observed=await web.search({query:query.query,maxResults:10,llmProvider:route.provider},combined)
      if(!live())return fixed('unknown')
      return normalizeRootWebResult(observed)??fixed('unknown')
    }catch{return fixed(entered?'unknown':'not_admitted')}
    finally{local.abort();active.delete(local)}
  }
  return Object.freeze({available,run,close(){closed=true;for(const a of active)a.abort()}})
}
