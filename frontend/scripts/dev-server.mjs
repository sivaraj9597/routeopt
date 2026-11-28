import http from 'node:http'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const port = Number(process.env.PORT || 5173)
const apiTarget = new URL(process.env.API_URL || 'http://127.0.0.1:8000')
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json' }
http.createServer((req, res) => {
  if (req.url.startsWith('/api/')) {
    const proxy = http.request({ hostname: apiTarget.hostname, port: apiTarget.port || 80, path: req.url, method: req.method, headers: { ...req.headers, host: apiTarget.host } }, upstream => {
      res.writeHead(upstream.statusCode || 502, upstream.headers); upstream.pipe(res)
    })
    proxy.on('error', () => { res.writeHead(502, { 'content-type': 'application/json' }); res.end(JSON.stringify({ detail: 'Cannot reach the API. Start the backend on port 8000.' })) })
    req.pipe(proxy); return
  }
  const pathname = decodeURIComponent(new URL(req.url, 'http://localhost').pathname)
  const target = path.resolve(root, `.${pathname === '/' ? '/index.html' : pathname}`)
  if (!target.startsWith(root + path.sep) && target !== path.join(root, 'index.html')) { res.writeHead(403); res.end('Forbidden'); return }
  fs.readFile(target, (err, data) => {
    if (err) { res.writeHead(404); res.end('Not found'); return }
    res.writeHead(200, { 'content-type': types[path.extname(target)] || 'application/octet-stream', 'cache-control': 'no-store' }); res.end(data)
  })
}).listen(port, '0.0.0.0', () => console.log(`RouteOpt frontend: http://localhost:${port} (API: ${apiTarget.href})`))
