// MIT. One reviewed workspace directory only. DSH rc.1 moved the public
// Workspace.path into its default Environment resources. Do not read private
// records or accept a workspace with extra directories as a one-path grant.
const raw=v=>v?.[Symbol.for('cordis.original')]??v
const validPath=p=>typeof p==='string'&&p.startsWith('/')&&!p.includes('\0')&&Buffer.byteLength(p)<=4096
const validToken=s=>typeof s==='string'&&s.length>0&&Buffer.byteLength(s)<=512&&!/[\p{Cc}\p{Cf}\p{Cs}\s]/u.test(s)
export function workspaceWitness(registry,id,path){
  if(!validToken(id)||!validPath(path))return null
  try{
    const w=registry.get(id)
    if(!w||w.id!==id)return null
    const same=()=>raw(registry.get(id))===raw(w)&&w.id===id
    const store=registry.environments
    // The rc.1 candidate never falls back to the removed .path contract.
    if(!store||typeof store.get!=='function'||typeof store.mainDirectory!=='function')return null
    const environmentId=w.defaultEnvironmentId
    if(!validToken(environmentId))return null
    const read=()=>{
      const env=store.get(environmentId),resources=env?.resources
      if(!env||env.id!==environmentId||typeof env.updatedAt!=='string'||!env.updatedAt||
         !Array.isArray(resources)||resources.length!==1||resources[0]?.kind!=='dir'||
         resources[0].path!==path||Object.keys(resources[0]).length!==2||
         store.mainDirectory(environmentId)!==path)return null
      return env.updatedAt
    }
    const revision=read()
    if(revision===null)return null
    const current=()=>{try{return same()&&raw(registry.environments)===raw(store)&&
      w.defaultEnvironmentId===environmentId&&read()===revision}catch{return false}}
    return current()?Object.freeze({workspace:w,current}):null
  }catch{return null}
}
