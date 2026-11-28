import fs from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const out = path.join(root, 'dist')
await fs.rm(out, { recursive: true, force: true })
await fs.mkdir(out, { recursive: true })
await fs.copyFile(path.join(root, 'index.html'), path.join(out, 'index.html'))
await fs.cp(path.join(root, 'src'), path.join(out, 'src'), { recursive: true })
console.log('Built dependency-free frontend into frontend/dist')
