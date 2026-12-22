// Packaging diagnostic only. Never import a dependency, start DSH or read a key.
import { readFile, realpath, stat } from 'node:fs/promises'
import { isAbsolute, join, relative, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

export async function checkInstall() {
  const root = await realpath(import.meta.dirname)
  const failed: string[] = []
  async function localFile(base: string, candidate: string) {
    const file = await realpath(candidate)
    const rel = relative(base, file)
    if (!rel || rel === '..' || rel.startsWith('..' + sep) || isAbsolute(rel))
      throw new Error('Outside package')
    const info = await stat(file)
    if (!info.isFile() || !info.size) throw new Error('Missing file')
    return file
  }
  async function json(base: string, name: string) {
    return JSON.parse(await readFile(await localFile(base, join(base, name)), 'utf8'))
  }
  async function check(label: string, inspect: () => Promise<unknown>) {
    try { await inspect() } catch { failed.push(label) }
  }
  for (const name of ['agent.ts', 'pet.ts', 'desktop.patch.yml']) {
    await check(name, () => localFile(root, join(root, name)))
  }
  // Compare direct dependencies against this product's exact pins. Use only
  // the SDK's ESM export and the CLI's pinned bin entry, not a global install.
  async function section(file: string, key: string) {
    try {
      const data = (await json(root, file))[key]
      if (data && typeof data === 'object' && !Array.isArray(data)) return data
    } catch { /* malformed or absent; report only the fixed filename */ }
    failed.push(file)
    return null
  }
  const product = await section('package.json', 'dependencies')
  const lock = await section('package-lock.json', 'packages')
  if (!product || !lock) return failed
  for (const name of ['@deepseek-ai/dsh', '@deepseek-ai/dsh-sdk-client']) {
    await check(name, async () => {
      const path = 'node_modules/' + name
      const dir = join(root, path)
      const installed = await json(dir, 'package.json')
      const pin = product[name]
      if (typeof pin !== 'string' || lock[path].version !== pin ||
          installed.name !== name || installed.version !== pin) throw new Error('Pin mismatch')
      if (name === '@deepseek-ai/dsh') {
        const bin = lock[path].bin.dsh
        if (typeof bin !== 'string' || typeof installed.bin?.dsh !== 'string' ||
            join(dir, installed.bin.dsh) !== join(dir, bin)) throw new Error('CLI mismatch')
        await localFile(dir, join(dir, bin))
      } else {
        // resolve() alone can return a URL even if its target file is absent.
        await localFile(dir, fileURLToPath(import.meta.resolve(name)))
      }
    })
  }
  return failed
}
