/** One official DSH tool in an independently provisioned weather-only QA.
 * No network provider is enabled here; its only receiver is the Host's
 * ephemeral exact private loopback port. Never enable the arbitrary web tool.
 */
import { defineTool } from '@deepseek-ai/dsh-tools'
import { writeFileSync,renameSync } from 'node:fs'
import { randomUUID } from 'node:crypto'
import { isAbsolute } from 'node:path'

export const name='kouwen-weather-readonly-fixture'
export const inject=['llm','tools']
const CITIES=Object.freeze({beijing:'北京',shanghai:'上海'})
const keys=(v,names)=>v&&typeof v==='object'&&!Array.isArray(v)&&
  Object.keys(v).length===names.length&&names.every(k=>Object.hasOwn(v,k))
const validPort=n=>Number.isSafeInteger(n)&&n>0&&n<65536
export function validWeatherFixture(v){
  return keys(v,['port','token','city','relativeDay','forecastDate'])&&validPort(v.port)&&
    typeof v.token==='string'&&/^[a-f0-9]{64}$/.test(v.token)&&((v.city==='beijing'&&v.relativeDay===3)||(v.city==='shanghai'&&v.relativeDay===1))&&typeof v.forecastDate==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(v.forecastDate)
}
function validResult(v,grant){
  const city=grant.city
  return keys(v,['city','cityLabel','forecastDate','timezone','maxTemperatureC','minTemperatureC','weatherCode','source'])&&
    v.city===city&&v.cityLabel===CITIES[city]&&v.forecastDate===grant.forecastDate&&
    v.timezone==='Asia/Shanghai'&&[v.maxTemperatureC,v.minTemperatureC].every(n=>typeof n==='number'&&Number.isFinite(n)&&n>=-100&&n<=80)&&
    v.minTemperatureC<=v.maxTemperatureC&&Number.isSafeInteger(v.weatherCode)&&v.weatherCode>=0&&v.weatherCode<=99&&
    v.source==='fixture:open-meteo'
}
const TOOL='weather_lookup'
const knownBlock=b=>b&&(
  b.type==='text'&&typeof b.text==='string'||
  b.type==='tool-call'&&b.name===TOOL&&typeof b.arguments==='string'||
  (b.type==='tool-addition'||b.type==='tool-removal')&&b.toolName===TOOL)

export function apply(ctx,config){
  if(!keys(config,['grant','rootSessionId','evidenceFile'])||!validWeatherFixture(config.grant)||
     !/^session-[a-f0-9]{32}$/.test(config.rootSessionId)||!isAbsolute(config.evidenceFile))
    throw Error('Invalid local weather fixture')
  const {grant,rootSessionId,evidenceFile}=config
  let streams=0,tools=0,reads=0,success=0,denied=0
  const report=()=>{
    const file=evidenceFile+'.'+randomUUID()
    writeFileSync(file,JSON.stringify({streams,tools,reads,success,denied}),{flag:'wx',mode:0o600})
    renameSync(file,evidenceFile)
  }
  const reject=()=>{denied++;report();throw Error('KOUWEN_WEATHER_DENIED')}
  ctx.on('llm/stream',(req,next)=>{
    let valid=false
    try {
      valid=req.signal?.aborted===false&&req.sessionId===rootSessionId&&req.provider==='deepseek-official'&&
        req.model==='deepseek-flash'&&req.maxTokens===1024&&req.reasoningEffort==='off'&&
        req.purpose===undefined&&Array.isArray(req.tools)&&req.tools.length===1&&req.tools[0]?.name===TOOL&&
        Array.isArray(req.messages)&&req.messages.every(m=>Array.isArray(m?.content)&&m.content.every(knownBlock))&&
        Buffer.byteLength(JSON.stringify({messages:req.messages,tools:req.tools,toolHistory:req.toolHistory}))<=65536&&
        streams<2
    }catch{/* no malformed request leaves this gate */}
    if(!valid)return reject()
    streams++;report();return next()
  },{global:true})
  ctx.on('tools/pre-execute',async(exec,next)=>{
    if(exec?.agent?.session?.id!==rootSessionId||exec?.name!==TOOL||exec?.signal?.aborted!==false||
       exec.host!==undefined||exec.parent!==undefined||tools!==0){
      denied++;report();return {kind:'deny',reason:'KOUWEN_WEATHER_DENIED'}
    }
    tools++;report();const decision=await next()
    return exec.signal.aborted?{kind:'cancel'}:decision
  },{global:true})
  ctx.tools.register(defineTool({
    name:TOOL,host:'independent',timeoutMs:10000,
    description:'Fetch the daily weather forecast for exactly the explicitly authorized city and relative day from the private Host receiver. No arbitrary locations, dates, URLs, files, or system action. Fixture results are synthetic, not live weather.',
    parameters:{city:{type:'string',required:true,enum:['beijing','shanghai'],description:'The requested city; Beijing or Shanghai only.'},
      relativeDay:{type:'integer',required:true,enum:[1,3],description:'Days after today: tomorrow 1, three days later 3.'}},
    output:{schema:{type:'object',additionalProperties:false,properties:{
      city:{type:'string',required:true},cityLabel:{type:'string',required:true},
      forecastDate:{type:'string',required:true},timezone:{type:'string',required:true},
      maxTemperatureC:{type:'number',required:true},minTemperatureC:{type:'number',required:true},weatherCode:{type:'integer',required:true},
      source:{type:'string',required:true}}},
      render:(_args,value)=>[{type:'text',text:JSON.stringify(value)}]},
    async execute(args,exec){
      if(!keys(args,['city','relativeDay'])||args.city!==grant.city||args.relativeDay!==grant.relativeDay||exec?.agent?.session?.id!==rootSessionId||
         exec?.signal?.aborted!==false||tools!==1||reads!==0)return reject()
      reads++;report()
      const res=await fetch('http://127.0.0.1:'+grant.port+'/weather',{
        method:'POST',redirect:'error',signal:AbortSignal.any([exec.signal,AbortSignal.timeout(8000)]),
        headers:{'Content-Type':'application/json','X-KouWen-Weather':grant.token},
        body:JSON.stringify({city:args.city,relativeDay:args.relativeDay})})
      if(!res.ok||res.headers.get('content-type')!=='application/json')return reject()
      const data=await res.text()
      if(data.length>4096||exec.signal.aborted)return reject()
      const value=JSON.parse(data)
      if(!validResult(value,grant))return reject()
      success++;report();return value
    }
  }))
  report()
}
