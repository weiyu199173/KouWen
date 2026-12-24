// Local visual cache only. The official settings Config remains authority.
// No credentials, task identity, permissions or arbitrary path on the wire.
import {randomUUID} from 'node:crypto'
import {homedir} from 'node:os'
import {isAbsolute,join} from 'node:path'
import {closeSync,constants,lstatSync,mkdirSync,openSync,realpathSync,renameSync,unlinkSync,writeFileSync} from 'node:fs'
import {appearanceValue} from './appearance.mjs'
const MODE=0o777
export const appearanceDataRoot=()=>process.env.XDG_DATA_HOME||join(homedir(),'.local','share')
const absent=error=>error?.code==='ENOENT'

function ownedDirectory(path,strict){
  const state=lstatSync(path)
  return state.isDirectory()&&!state.isSymbolicLink()&&state.uid===process.getuid()&&
    realpathSync(path)===path&&(strict?(state.mode&MODE)===0o700:!(state.mode&0o022))
}
function ensureDirectory(path,strict){
  try{mkdirSync(path,{mode:0o700})}catch(error){if(error?.code!=='EEXIST')throw error}
  return ownedDirectory(path,strict)
}
function safeTarget(path){
  try{
    const s=lstatSync(path)
    return s.isFile()&&!s.isSymbolicLink()&&s.uid===process.getuid()&&s.nlink===1&&
      (s.mode&MODE)===0o600&&s.size<=256
  }catch(error){return absent(error)}
}

/** Publish only an actually accepted, exact visual value in the canonical
 * private data directory. Failure is not a successful visual update. */
export function publishAppearance(dataRoot,value){
  const v=appearanceValue(value)
  if(process.platform!=='linux'||typeof process.getuid!=='function'||typeof dataRoot!=='string'||
    !isAbsolute(dataRoot)||v===null)return false
  let fd,tmp
  try{
    if(!ownedDirectory(dataRoot,false))return false
    const parent=join(dataRoot,'kouwen'),dir=join(parent,'appearance')
    // The pre-existing workspace parent may be 0755. Leave it unchanged;
    // precisely this new visual-cache subdirectory is private (0700).
    if(!ensureDirectory(parent,false)||!ensureDirectory(dir,true))return false
    const target=join(dir,'accepted.json')
    if(!safeTarget(target))return false
    tmp=join(dir,'.accepted-'+randomUUID()+'.tmp')
    fd=openSync(tmp,constants.O_CREAT|constants.O_EXCL|constants.O_WRONLY|constants.O_NOFOLLOW,0o600)
    writeFileSync(fd,JSON.stringify(v)+'\n','utf8')
    closeSync(fd);fd=undefined
    if(!ownedDirectory(dir,true)||!safeTarget(target))return false
    renameSync(tmp,target);tmp=undefined
    return true
  }catch{return false}
  finally{
    if(fd!==undefined)try{closeSync(fd)}catch{}
    if(tmp!==undefined)try{unlinkSync(tmp)}catch{}
  }
}
