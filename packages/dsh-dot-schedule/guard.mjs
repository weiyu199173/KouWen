// MIT. Installed inside the dedicated official preset; default deny even if
// the independent root bridge or its physical pairing is absent.
export const name='kouwen-dot-schedule-guard'
export function apply(ctx){
  ctx.on('agent/pre-step',async(p,next)=>{
    const owner=ctx.get('kouwenDotSchedule')
    if(!owner||await owner.admit(p)!==true)return {kind:'reject'}
    const decision=await next()
    return owner.currentStep(p)===true?decision:{kind:'reject'}
  },{prepend:true})
}
