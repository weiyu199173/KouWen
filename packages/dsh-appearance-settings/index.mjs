// Host face of an independent settings-only official DSH plugin.
import z from '@deepseek-ai/schemastery'
import {appearanceConfig,createAppearanceSource} from './appearance.mjs'
export const name='kouwen-appearance'
export const inject=['settings']
export const Config=appearanceConfig(z)
export function apply(ctx,config){
  const source=createAppearanceSource(config)
  ctx.effect(()=>ctx.settings.configure({auto:false},ctx.fiber))
  ctx.provide('kouwenAppearance',source.view)
  ctx.on('loader/volatile-update',source.refresh)
  ctx.effect(()=>source.close)
}
