"""Follow-up to the fixed final VIS patch: use original Horizon idle mesh and exact Chinese headline."""
from pathlib import Path
import sys, subprocess
D,K=map(lambda x:Path(x).resolve(),sys.argv[1:])
B=D/'packages/client/ui-brand-official/src/client'
L=D/'packages/client/ui-conversation/src/client/locales.ts'
def once(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)
raw=(K/'docs/motion/model.js').read_text()
raw=once(raw,"})(typeof module==='object'?module.exports:window);","})(optics);")
(B/'horizon-idle.js').write_text('const optics = {};\n'+raw+'\nexport const KWLight = optics.KWLight;\n')
(B/'horizon-idle.d.ts').write_text('export const KWLight: { Rig: new (key: string) => { step(dt: number, still?: boolean): unknown }; render(w: number, h: number, pose: unknown, pixels: Uint8ClampedArray): void }\n')
f=B/'KouWenBrand.tsx'
s=once(f.read_text(),"import type { ReactNode } from 'react'","import { useEffect, useRef, type ReactNode } from 'react'\nimport { KWLight } from './horizon-idle.js'")
old='''export function KouWenFrame({ hero, children }: HeroFrameOwnerProps & { children: ReactNode }) {
  return <div className={css.layer}>{hero && <div className={css.field} aria-hidden="true" data-kouwen-home-field="" />}{children}</div>
}'''
new='''function HorizonIdle() {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = ref.current
    if (!canvas || !window.matchMedia) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    const rig = new KWLight.Rig('idle'), w = 160, h = 128
    const image = ctx.createImageData(w,h)
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)')
    const contrast = window.matchMedia('(forced-colors: active)')
    let timer: ReturnType<typeof setTimeout> | undefined, last = 0, disposed = false
    function stop() { if (timer !== undefined) clearTimeout(timer); timer = undefined; last = 0 }
    function frame() {
      timer = undefined
      if (disposed || document.hidden || contrast.matches) return
      const now = performance.now(), dt = last ? Math.min(.14,(now-last)/1000) : .04
      last = now
      KWLight.render(w,h,rig.step(dt,reduced.matches),image.data)
      ctx!.putImageData(image,0,0)
      if (!reduced.matches) timer = setTimeout(frame,Math.max(0,1000/14-(performance.now()-now)))
    }
    function refresh() { stop(); frame() }
    reduced.addEventListener('change',refresh); contrast.addEventListener('change',refresh)
    document.addEventListener('visibilitychange',refresh); refresh()
    return () => { disposed = true; stop(); reduced.removeEventListener('change',refresh); contrast.removeEventListener('change',refresh); document.removeEventListener('visibilitychange',refresh) }
  },[])
  return <canvas ref={ref} width={160} height={128} className={css.field} aria-hidden="true" data-kouwen-home-field="" />
}
export function KouWenFrame({ hero, children }: HeroFrameOwnerProps & { children: ReactNode }) {
  return <div className={css.layer}>{hero && <HorizonIdle />}{children}</div>
}'''
f.write_text(once(s,old,new))
f=B/'KouWenBrand.module.css'
f.write_text(once(f.read_text(),'.field { position:absolute; inset:0; z-index:-1; pointer-events: none; background:radial-gradient(ellipse 65% 6% at 50% 47%, transparent 54%, var(--dsw-alias-state-business-primary) 65%, transparent 82%); opacity:.14; }','.field { position:absolute; inset:0; z-index:-1; width:100%; height:100%; display:block; object-fit:contain; pointer-events: none; opacity:.32; }'))
translations=[('探索未至之境','指给它看。随时改口。'),('Into the Unknown','Point it out. Change your mind anytime.'),('未知への挑戦','指し示して。いつでも言い直せる。'),('Hacia lo desconocido','Señálalo. Cambia de idea cuando quieras.'),("Dans l’inconnu",'Montrez-le. Changez d’avis à tout moment.'),("Dans l'inconnu",'Montrez-le. Changez d’avis à tout moment.'),('Ins Unbekannte','Zeig es. Ändere jederzeit deine Meinung.'),('В неизвестность','Покажите. Меняйте решение в любой момент.'),('Para o desconhecido','Aponte. Mude de ideia quando quiser.')]
s=L.read_text();lines=[];count=0
for line in s.splitlines(keepends=True):
    if "'hero.headline':" in line:
        count+=1
        for old,new in translations:line=line.replace(old,new)
    lines.append(line)
assert count==8 and '指给它看。随时改口。' in ''.join(lines)
L.write_text(''.join(lines))
for root in [D/'packages/client/ui-conversation/tests',D/'apps/web/tests/expected',D/'snapshots/web']:
    if not root.exists():continue
    for f in root.rglob('*'):
        if not f.is_file() or f.suffix not in ('.md','.ts','.tsx'):continue
        s=f.read_text();t=s
        for old,new in translations:t=t.replace(old,new)
        if s!=t:f.write_text(t)
f=D/'docs/kouwen-vis/check_assets.py'
s=f.read_text()
s=once(s,"'packages/client/ui-conversation',","")
pos=s.index("print('VIS static: 8 SVG paths")
s=s[:pos]+'''actual=set(subprocess.check_output(['git','diff','--name-only','a27af8b','--','packages/client/ui-conversation'],cwd=ROOT,text=True).splitlines())
assert actual <= {'packages/client/ui-conversation/src/client/locales.ts','packages/client/ui-conversation/tests/skeleton.client.spec.tsx'},actual
'''+s[pos:]
f.write_text(s)
print('DSH hero+headline follow-up generated')

# The joint distribution selects the official, already bundled optional input on
# fresh profiles only. Existing user profiles keep their own extension choices.
f=D/'apps/desktop/src/project-manager.ts'
s=f.read_text()
s=once(s,'initProfile(projectDir, DESKTOP_BUNDLES)',"initProfile(projectDir, [...DESKTOP_BUNDLES, '@deepseek-ai/dsh-experimental-voice-input-bundle'])")
f.write_text(s)
print('Fresh joint desktop profile enables original official voice input')

f=D/'scripts/optional-bundles.spec.ts'
s=once(f.read_text(),"globSync, mkdtempSync, readFileSync, rmSync","globSync, mkdtempSync, readFileSync, rmSync, writeFileSync")
s+="""
it('KouWen fresh desktop profile selects native voice once and preserves user edits', () => {
  const dir = mkdtempSync(join(tmpdir(), 'kouwen-desktop-voice-'))
  onTestFinished(() => rmSync(dir,{recursive:true,force:true}))
  const voice='@deepseek-ai/dsh-experimental-voice-input-bundle'
  createPluginProfile(dir)
  const names=readProfileManifest('test',dir).dsh?.profile?.bundles ?? []
  expect(names.filter(x=>x===voice)).toHaveLength(1)
  const rows=flattenRows(composeEntries(names.map(x=>bundle(x).patches)))
  for(const id of ['speech-to-text','speech-to-text-sensevoice','speech-to-text-deepseek','api-speech-to-text','ui-voice-input']){
    expect(rows.filter(x=>x.id===id)).toHaveLength(1)
  }
  const path=join(dir,'package.json')
  const user=JSON.parse(readFileSync(path,'utf8'))
  user.dsh.profile.bundles=user.dsh.profile.bundles.filter((x:string)=>x!==voice)
  writeFileSync(path,JSON.stringify(user,null,2)+'\\n')
  createPluginProfile(dir)
  expect(readProfileManifest('test',dir).dsh?.profile?.bundles).not.toContain(voice)
})
"""
f.write_text(s)
