import { open } from 'node:fs/promises'

async function readPng(path: string) {
  const file = await open(path, 'r')
  try {
    const info = await file.stat()
    if (!info.isFile() || info.size > 10 * 1024 * 1024) throw new Error('Invalid file')
    const bytes = await file.readFile()
    if (!bytes.subarray(0, 8).equals(Buffer.from('89504e470d0a1a0a', 'hex'))) throw new Error('Invalid PNG')
    return bytes
  } finally { await file.close() }
}

const [flag, upload, path, ...extra] = process.argv.slice(2)
const valid = flag === '--send-goal' && !extra.length &&
  (upload === undefined || (upload === '--upload-png-to-files' && path))
if (flag === '--check-install' && process.argv.length === 3) {
  try {
    const { checkInstall } = await import('./install-check.ts')
    const failed = await checkInstall()
    console.log(JSON.stringify({kind:'local-dsh-entry-files', failed, dshStarted:false}))
    if (failed.length) process.exitCode = 1
  } catch {
    console.error('无法完成本地组件检查。请核对源码包是否完整。')
    process.exitCode = 1
  }
} else if (!valid || !process.env.DEEPSEEK_API_KEY) {
  console.error('设置 DEEPSEEK_API_KEY，通过标准输入给出目标。--send-goal 发送文字到 DeepSeek。可选 --upload-png-to-files 路径 允许 DSH 向 Files 上传图片（可能远端保留），也可能内联发送。断网检查本地组件：node cli.ts --check-install。')
  process.exitCode = 2
} else {
  class InstallError extends Error {}
  const stop = new AbortController()
  process.once('SIGINT', () => stop.abort())
  try {
    const { propose } = await import('./agent.ts').catch(() => {
      throw new InstallError()
    })
    const goal = await process.stdin.setEncoding('utf8').toArray()
    const png = path ? await readPng(path) : undefined
    const result = await propose({goal:goal.join(''), png, apiKey:process.env.DEEPSEEK_API_KEY,
      signal:AbortSignal.any([stop.signal, AbortSignal.timeout(60000)])})
    stop.signal.throwIfAborted()
    console.log(JSON.stringify(result))
  } catch (error) {
    console.error(error instanceof InstallError ? '未能加载本地 DSH 组件。请先运行 node cli.ts --check-install。'
      : '请求已停止或未取得完整建议。没有提交键鼠操作。')
    process.exitCode = 1
  }
}
