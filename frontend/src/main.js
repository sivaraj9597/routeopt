const $ = (s, root = document) => root.querySelector(s)
const COLORS = ['#6366f1', '#06b6d4', '#f59e0b', '#ec4899', '#10b981', '#f97316', '#8b5cf6', '#ef4444']
const state = { tab: 'plan', locations: [], history: [], result: null, busy: false, picking: false, map: null, mapLayer: null, toastTimer: null }
const api = async (path, options = {}) => {
  let response
  try { response = await fetch(`/api${path}`, { headers: { 'Content-Type': 'application/json' }, ...options }) }
  catch { throw new Error('Cannot reach the API. Start the backend at http://localhost:8000.') }
  if (response.status === 204) return null
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = data.detail
    throw new Error(Array.isArray(detail) ? detail.map(x => `${x.loc.slice(1).join('.')}: ${x.msg}`).join('; ') : detail || response.statusText)
  }
  return data
}
const post = (path, body) => api(path, { method: 'POST', body: JSON.stringify(body) })
const hm = n => `${String(Math.floor(n / 60) % 24).padStart(2, '0')}:${String(n % 60).padStart(2, '0')}`
const mins = s => { const [h, m] = s.split(':').map(Number); return h * 60 + m }
const km = n => (n / 1000).toFixed(1)
const dur = n => n >= 60 ? `${Math.floor(n / 60)}h ${n % 60}m` : `${n}m`
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])
const stops = () => state.locations.filter(x => !x.is_depot)
function toast(message, kind = 'err') {
  let el = $('.toast'); if (!el) { el = document.createElement('div'); el.className = 'toast'; document.body.append(el) }
  el.className = `toast ${kind}`; el.textContent = message
  clearTimeout(state.toastTimer); state.toastTimer = setTimeout(() => el.remove(), 5000)
}
async function guarded(fn) {
  if (state.busy) return
  state.busy = true; document.querySelectorAll('button').forEach(b => { if (b.dataset.busy !== 'keep') b.disabled = true })
  try { await fn() } catch (e) { toast(e.message) }
  finally { state.busy = false; render() }
}
async function refresh() {
  const [locations, history] = await Promise.all([api('/locations'), api('/routes')])
  state.locations = locations; state.history = history
}
function header() {
  const s = state.result?.summary
  return `<header><div class="brand"><div class="logo">◈</div><div><h1>RouteOpt</h1><p>Delivery route optimization</p></div></div><div class="kpis">
    <div class="kpi"><span>Stops</span><strong>${stops().length}</strong><small>${state.locations.length - stops().length} depot</small></div>
    <div class="kpi"><span>Distance</span><strong>${s ? `${km(s.distance_m)} km` : '—'}</strong><small>${s ? `${s.vehicles_used} vehicle(s)` : ''}</small></div>
    <div class="kpi"><span>Drive time</span><strong>${s ? dur(s.drive_min) : '—'}</strong><small>${s ? `back by ${hm(s.finish_min)}` : ''}</small></div>
    <div class="kpi good"><span>Saved vs input order</span><strong>${s ? `${s.savings_pct}%` : '—'}</strong></div>
  </div></header>`
}
function planPanel() {
  const r = state.result, s = r?.summary
  return `<section class="panel"><div class="grid2">
    <label class="full">Plan name<input id="plan-name" value="Morning run" /></label>
    <label>Vehicles<input id="vehicles" type="number" min="1" max="20" value="2" /></label>
    <label>Capacity / vehicle<input id="capacity" type="number" min="1" value="30" /></label>
    <label>Depart at<input id="start" type="time" value="08:00" /></label>
    <label>Avg speed (km/h)<input id="speed" type="number" min="5" max="120" value="30" /></label>
    <label class="full">Minimize<div class="seg"><button type="button" class="on" data-objective="distance">Total distance</button><button type="button" data-objective="time">Travel time</button></div></label>
  </div><button class="primary" id="optimize" ${stops().length ? '' : 'disabled'}>⚡ Optimize routes</button>
  ${stops().length ? '' : '<p class="hint">Add stops or load sample data first.</p>'}
  ${r ? `<div class="results"><h3>Comparison <small>optimized vs. input order</small></h3>
    ${compare('Distance', s.baseline.distance_m, s.distance_m, v => `${km(v)} km`)}
    ${compare('Drive time', s.baseline.drive_min, s.drive_min, dur)}
    ${r.unassigned.length ? `<div class="warn"><b>Unassigned (${r.unassigned.length}):</b> ${r.unassigned.map(x => esc(x.name)).join(', ')}<br><small>Capacity or time window made these stops infeasible. Add vehicles or widen windows.</small></div>` : ''}
    ${r.routes.map((route, i) => `<div class="route"><div class="route-h" style="border-color:${COLORS[i % COLORS.length]}"><span class="dot" style="background:${COLORS[i % COLORS.length]}"></span><b>Vehicle ${route.vehicle}</b><span>${km(route.distance_m)} km · ${dur(route.duration_min)} · load ${route.load}</span></div><ol>${route.stops.map(x => `<li><span>${esc(x.name)}</span><em>${hm(x.arrival_min)}${x.wait_min > 0 ? ` <i>(wait ${x.wait_min}m)</i>` : ''}</em></li>`).join('')}</ol></div>`).join('')}
  </div>` : ''}</section>`
}
function compare(label, base, opt, fmt) {
  const max = Math.max(base, opt, 1)
  return `<div class="cmp"><div class="cmp-h"><span>${label}</span><b>${fmt(opt)} <i>vs ${fmt(base)}</i></b></div><div class="bar"><div class="fill base" style="width:${base / max * 100}%"></div></div><div class="bar"><div class="fill opt" style="width:${opt / max * 100}%"></div></div></div>`
}
function stopsPanel() {
  return `<section class="panel"><form id="location-form" class="grid2">
    <label class="full">Name<input name="name" required placeholder="e.g. Acme Store"></label>
    <label class="full">Address (geocoded if no coordinates)<input name="address" placeholder="Street, city"></label>
    <label>Latitude<input name="lat" type="number" step="any"></label><label>Longitude<input name="lng" type="number" step="any"></label>
    <button type="button" class="ghost full ${state.picking ? 'on' : ''}" id="pick">${state.picking ? '📍 Click the map to set position…' : '📍 Pick on map'}</button>
    <label>Demand<input name="demand" type="number" min="0" value="1"></label><label>Service (min)<input name="service_min" type="number" min="0" value="5"></label>
    <label>Window opens<input name="tw_start" type="time" value="09:00"></label><label>Window closes<input name="tw_end" type="time" value="18:00"></label>
    <label class="check full"><input name="is_depot" type="checkbox"> This is the depot</label><button class="primary full">Add location</button>
  </form><button class="ghost" id="sample">Load sample data</button><ul class="list">${state.locations.map(l => `<li><div><b>${l.is_depot ? '★ ' : ''}${esc(l.name)}</b><small>${l.is_depot ? 'Depot' : `demand ${l.demand} · ${hm(l.tw_start)}–${hm(l.tw_end)}`}</small></div><button class="x" data-delete-location="${l.id}" title="Delete">✕</button></li>`).join('')}</ul></section>`
}
function historyPanel() {
  return `<section class="panel"><h3>Saved route plans</h3>${state.history.length ? `<ul class="list">${state.history.map(h => `<li><div><b>${esc(h.name)}</b><small>${new Date(h.created_at).toLocaleString()} · ${km(h.summary.distance_m)} km · ${h.summary.savings_pct}% saved</small></div><button class="ghost" data-open-route="${h.id}">Open</button><button class="x" data-delete-route="${h.id}" title="Delete">✕</button></li>`).join('')}</ul>` : '<p class="hint">No saved plans yet. Optimize a route to create history.</p>'}</section>`
}
function render() {
  const tabs = [['plan', 'Optimize'], ['stops', `Stops (${stops().length})`], ['history', `History (${state.history.length})`]]
  $('#root').innerHTML = `${header()}<main><aside><nav class="tabs">${tabs.map(([k, t]) => `<button data-tab="${k}" class="${state.tab === k ? 'on' : ''}">${t}</button>`).join('')}</nav>${state.tab === 'plan' ? planPanel() : state.tab === 'stops' ? stopsPanel() : historyPanel()}</aside><div class="mapwrap"><div id="map" class="map"></div></div></main>`
  bind(); drawMap()
}
function bind() {
  document.querySelectorAll('[data-tab]').forEach(b => b.addEventListener('click', () => { state.tab = b.dataset.tab; render() }))
  document.querySelectorAll('[data-objective]').forEach(b => b.addEventListener('click', () => { document.querySelectorAll('[data-objective]').forEach(x => x.classList.toggle('on', x === b)) }))
  $('#optimize')?.addEventListener('click', () => guarded(async () => {
    const objective = $('[data-objective].on')?.dataset.objective || 'distance'
    state.result = await post('/optimize', { name: $('#plan-name').value || 'Route plan', vehicles: +$('#vehicles').value, capacity: +$('#capacity').value, objective, start_min: mins($('#start').value), speed_kmh: +$('#speed').value })
    await refresh(); state.tab = 'plan'; toast(state.result.unassigned.length ? `Plan ready — ${state.result.unassigned.length} stop(s) could not be served` : 'Optimized plan ready', state.result.unassigned.length ? 'err' : 'ok')
  }))
  $('#location-form')?.addEventListener('submit', e => { e.preventDefault(); guarded(async () => {
    const f = new FormData(e.currentTarget), hasCoords = f.get('lat') !== '' && f.get('lng') !== ''
    await post('/locations', { name: f.get('name'), address: f.get('address'), lat: hasCoords ? +f.get('lat') : null, lng: hasCoords ? +f.get('lng') : null, demand: +f.get('demand'), service_min: +f.get('service_min'), tw_start: mins(f.get('tw_start')), tw_end: mins(f.get('tw_end')), is_depot: f.get('is_depot') === 'on' })
    state.result = null; await refresh(); toast('Location added', 'ok')
  }) })
  $('#pick')?.addEventListener('click', () => { state.picking = !state.picking; render() })
  $('#sample')?.addEventListener('click', () => guarded(async () => { await post('/seed', {}); state.result = null; await refresh(); toast('Sample data loaded', 'ok') }))
  document.querySelectorAll('[data-delete-location]').forEach(b => b.addEventListener('click', () => guarded(async () => { await api(`/locations/${b.dataset.deleteLocation}`, { method: 'DELETE' }); state.result = null; await refresh() })))
  document.querySelectorAll('[data-open-route]').forEach(b => b.addEventListener('click', () => guarded(async () => { state.result = await api(`/routes/${b.dataset.openRoute}`); state.tab = 'plan' })))
  document.querySelectorAll('[data-delete-route]').forEach(b => b.addEventListener('click', () => guarded(async () => { await api(`/routes/${b.dataset.deleteRoute}`, { method: 'DELETE' }); if (state.result?.id === +b.dataset.deleteRoute) state.result = null; await refresh() })))
}
function drawMap() {
  const el = $('#map'); if (!el || !window.L) { if (el) el.innerHTML = '<div class="map-fallback">Map tiles require an internet connection. Route planning still works.</div>'; return }
  if (state.map) { state.map.remove(); state.map = null }
  const map = state.map = L.map(el).setView([12.97, 77.59], 11)
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { attribution: '© OpenStreetMap contributors', maxZoom: 19 }).addTo(map)
  const layer = L.layerGroup().addTo(map), pts = []
  const marker = (p, label, color, tip, cls = '') => {
    pts.push(p); const icon = L.divIcon({ className: '', html: `<div class="pin ${cls}" style="background:${color}"><span>${label}</span></div>`, iconSize: [30, 30], iconAnchor: [15, 15] })
    L.marker(p, { icon }).bindTooltip(tip).addTo(layer)
  }
  const result = state.result
  if (result) {
    const depot = result.depot, dp = [depot.lat, depot.lng]
    result.routes.forEach((route, i) => { const color = COLORS[i % COLORS.length], line = [dp, ...route.stops.map(x => [x.lat, x.lng]), dp]; L.polyline(line, { color, weight: 5, opacity: .85 }).addTo(layer); route.stops.forEach((x, k) => marker([x.lat, x.lng], k + 1, color, `${esc(x.name)} · Vehicle ${route.vehicle}`)) })
    result.unassigned.forEach(x => marker([x.lat, x.lng], '!', '#64748b', `${esc(x.name)} · Unassigned`, 'dim'))
    marker(dp, '★', '#0f172a', `${esc(depot.name)} · Depot`, 'depot')
  } else state.locations.forEach(x => marker([x.lat, x.lng], x.is_depot ? '★' : '•', x.is_depot ? '#0f172a' : '#6366f1', esc(x.name), x.is_depot ? 'depot' : ''))
  if (pts.length) map.fitBounds(pts, { padding: [45, 45], maxZoom: 14 })
  map.on('click', e => { if (!state.picking) return; const lat = $('input[name="lat"]'), lng = $('input[name="lng"]'); if (lat && lng) { lat.value = e.latlng.lat.toFixed(6); lng.value = e.latlng.lng.toFixed(6); state.picking = false; $('#pick').textContent = '📍 Pick on map'; $('#pick').classList.remove('on') } })
  setTimeout(() => map.invalidateSize(), 80)
}
async function start() {
  try { await refresh(); render(); const health = await api('/health'); if (health.status !== 'ok') toast('API health check failed') }
  catch (e) { $('#root').innerHTML = `${header()}<main><section class="panel"><h2>Backend connection needed</h2><p>${esc(e.message)}</p><p>Start the RouteOpt API on port 8000, then refresh this page.</p></section></main>` }
}
start()
