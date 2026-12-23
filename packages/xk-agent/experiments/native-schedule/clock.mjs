// Process-local synthetic wall time only. Never changes the OS clock or product.
if (process.env.DEEPSEEK_API_KEY !== 'offline-fixture' ||
    !/^http:\/\/127\.0\.0\.1:\d+$/.test(process.env.DEEPSEEK_BASE_URL ?? '') ||
    !['0','185000'].includes(process.env.XK_SCHEDULE_QA_OFFSET))
  throw Error('Schedule fixture clock refused')
const offset=Number(process.env.XK_SCHEDULE_QA_OFFSET)
const ActualDate=Date
globalThis.Date=new Proxy(ActualDate,{
  construct(target,args,newTarget){return Reflect.construct(target,args.length?args:[ActualDate.now()+offset],newTarget)},
  apply(){return new ActualDate(ActualDate.now()+offset).toString()},
  get(target,key,receiver){if(key==='now')return ()=>ActualDate.now()+offset;return Reflect.get(target,key,receiver)}
})
