// Host face of an independent settings-only official DSH plugin.
import z from '@deepseek-ai/schemastery'
import {appearanceConfig,createAppearanceSource,createClarificationSpeechSource} from './appearance.mjs'
import {appearanceDataRoot,publishAppearance} from './appearance-file.mjs'
export const name='kouwen-appearance'
export const inject=['settings']
export const Config=appearanceConfig(z)
export function apply(ctx,config){
  const source=createAppearanceSource(config)
  const voice=createClarificationSpeechSource(config)
  ctx.effect(()=>ctx.settings.configure({auto:false},ctx.fiber))
  ctx.provide('kouwenAppearance',source.view)
  ctx.provide('kouwenClarificationSpeech',voice.view)
  const dataRoot=appearanceDataRoot()
  const publish=()=>{
    const accepted=source.view.getSnapshot()
    if(accepted!==null)publishAppearance(dataRoot,accepted.value)
  }
  ctx.effect(()=>source.view.subscribe(publish))
  publish()
  ctx.on('loader/volatile-update',()=>{source.refresh();voice.refresh()})
  ctx.effect(()=>()=>{source.close();voice.close()})
}
