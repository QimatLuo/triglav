'use strict';
let D;
const $app = document.getElementById('app');
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const enc = encodeURIComponent;
const code = s => `<code>${esc(s)}</code>`;
const a = (href, html) => `<a href="#/${href}">${html}</a>`;
const pct = p => p >= 0.01 ? (p * 100).toFixed(2) + '%' : p >= 1e-5 ? (p * 100).toFixed(4) + '%' : p > 0 ? (p * 100).toExponential(2) + '%' : '0%';
const kills = p => p > 0 ? Math.round(1 / p).toLocaleString() : '—';

const itemName = id => {
  if (id.startsWith('gold,')) { const [, lo, hi] = id.split(','); return `Gold ${lo}–${hi}`; }
  return D.items[id]?.n || '?';
};
const icon = (id, cls = 'icon') => D.items[id]?.i ? `<img class="${cls}" src="img/${encodeURIComponent(D.items[id].i)}.png" alt="" loading="lazy">` : '';
const ITEM_FLAGS = [[1, 'Other'], [4, 'Potion'], [8, 'Puppet'], [16, 'Ring'], [32, 'Armor'], [64, 'Helm'], [128, 'Gloves'], [256, 'Boots'], [512, 'Sword'], [1024, 'Shield'], [2048, 'Axe'], [4096, 'Mantle'], [8192, 'Dagger'], [16384, 'Nosave'], [32768, 'Freshy'], [65536, 'NoStorage'], [131072, 'ActiveAddon'], [262144, 'Ticket']];
const typeName = t => typeof t === 'number' ? ITEM_FLAGS.filter(([b]) => t & b).map(([, n]) => n).join(' · ') || String(t) : (t || '');
const mobImg = (k, cls = 'mob') => D.enemies[k]?.img ? `<img class="${cls}" src="img/mob/${encodeURIComponent(D.enemies[k].img)}.png" alt="" loading="lazy">` : '';
const floorName = s => D.floors[s]?.n || '';
const enemyName = k => D.enemies[k]?.n || k;
const lk = {
  floor: s => a('floor/' + enc(s), code(s)) + (floorName(s) ? ` <span class="muted">${esc(floorName(s))}</span>` : ''),
  enemy: k => a('enemy/' + enc(k), mobImg(k) + esc(enemyName(k))) + ' ' + a('enemy/' + enc(k), code(k)),
  list: n => a('list/' + enc(n), code(n)),
  item: id => D.items[id] ? a('item/' + enc(id), icon(id) + esc(itemName(id))) + ' ' + a('item/' + enc(id), code(id)) : `${esc(itemName(id))} ${code(id)}`,
  flag: f => a('flag/' + enc(f), code(f)),
};
const linkFlags = s => esc(s).replace(/(W?)F(\d+)\[([^\]]+)\]/g, (m, w, n, bits) =>
  `${w}F${n}[` + bits.split(',').map(b => { const [bn, v] = b.split('='); return a('flag/' + enc(`${w}F${n}.${bn}`), `<code>${bn}=${v}</code>`); }).join(',') + ']');

// ---------- indexes ----------
const IX = {};
function buildIndexes() {
  IX.listLen = {};
  for (const [n, l] of Object.entries(D.lists)) IX.listLen[n] = Object.values(l).reduce((x, y) => x + y, 0);
  IX.spawnsByScene = groupBy(D.spawns, s => s.scene);
  IX.spawnsByEnemy = groupBy(D.spawns, s => s.e);
  IX.jumpsTo = groupBy(D.jumps, j => j.to);
  IX.jumpsFrom = groupBy(D.jumps, j => j.scene);
  IX.chestsByScene = groupBy(D.chests, c => c.scene);
  IX.listUsers = {};
  const use = (n, u) => (IX.listUsers[n] ||= []).push(u);
  for (const [k, e] of Object.entries(D.enemies)) if (e.drop.kind === 'lists') for (const [n, w, ne] of e.drop.lists) use(n, { t: 'enemy', k, w, ne });
  for (const [s, f] of Object.entries(D.floors)) for (const [n, w, ne] of f.common) use(n, { t: 'floor', s, w, ne });
  for (const c of D.chests) for (const [n, w, ne] of c.lists) use(n, { t: 'chest', s: c.scene, path: c.path, w, ne });
  IX.itemLists = {};
  for (const [n, l] of Object.entries(D.lists)) for (const [id, c] of Object.entries(l)) (IX.itemLists[id] ||= []).push([n, c]);
  IX.byK = groupBy(Object.entries(D.items).filter(([, v]) => v.k), ([, v]) => v.k);
  IX.spawnedOnDeath = {};
  for (const [k, e] of Object.entries(D.enemies)) for (const t of e.sod || []) (IX.spawnedOnDeath[t] ||= []).push(k);
  IX.tradesByScene = {};
  const seenUse = new Set();
  for (const us of Object.values(D.itemUses)) for (const u of us) {
    const key = `${u.scene}|${u.path}|${u.cls}`;
    if ((u.res || u.s.consumes) && !seenUse.has(key) && seenUse.add(key)) (IX.tradesByScene[u.scene] ||= []).push(u);
  }
  IX.shopsSelling = {};
  (D.shops || []).forEach((sh, i) => { const st = shopStock(sh); for (const r of [...st.nec, ...st.pool]) (IX.shopsSelling[r.id] ||= []).push([i, r]); });
}
function groupBy(arr, f) { const m = {}; for (const x of arr) (m[f(x)] ||= []).push(x); return m; }

// ---------- probabilities ----------
function listShares(lists) {
  const W = lists.reduce((s, l) => s + l[1], 0) || 1;
  return lists.map(([n, w, ne]) => ({ n, w, ne, W, p: w / W * Math.min(ne, 100) / 100 }));
}
function itemProbs(lists) {
  const m = new Map();
  for (const { n, p } of listShares(lists)) {
    const l = D.lists[n]; if (!l) continue;
    const len = IX.listLen[n];
    for (const [id, c] of Object.entries(l)) m.set(id, (m.get(id) || 0) + p * c / len);
  }
  return m;
}
// Drop per kill (EnemyController.doDrop / CustomItemDropperFor*.doCustonDrop), without a seasonal event:
// own dropper → its lists; isUseCommonDrop → if that roll gives nothing, roll the floor common table too;
// no dropper → isFixedDrop item, else the floor common table.
const emptyP = lists => Math.max(0, 1 - listShares(lists).reduce((s, l) => s + l.p, 0));
function commonShare(k) {
  const d = D.enemies[k].drop;
  if (d.disabled) return 0;
  if (d.kind === 'stage') return 1;
  return d.kind === 'lists' && d.common ? emptyP(d.lists) : 0;
}
const EP = new Map();
function enemyProbs(k, scene) {
  const key = k + '|' + (scene || '');
  if (EP.has(key)) return EP.get(key);
  const d = D.enemies[k].drop, m = new Map(); EP.set(key, m);
  if (d.disabled) return m;
  for (const [id, p] of d.kind === 'fixed' ? [[d.item, 1]] : d.kind === 'lists' ? itemProbs(d.lists) : []) m.set(id, p);
  const c = commonShare(k);
  if (c > 0 && scene) for (const [id, p] of itemProbs(D.floors[scene]?.common || [])) m.set(id, (m.get(id) || 0) + c * p);
  return m;
}
const bossFixedNote = d => d.bossFixed ? `<div class="small">${d.bossFixed.item ? lk.item(d.bossFixed.item) : 'nothing'} instead of the lists while ${d.bossFixed.whenMatch ? '' : 'NOT '}${Object.entries(d.bossFixed.s).map(([k, v]) => `${k} ${v.map(linkFlags).join(' & ')}`).join(' ') || '(no flags)'} <span class="muted">(e.g. the first kill)</span></div>` : '';

// ---------- conditions ----------
function hasCond(g) {
  const s = g.s || {};
  return ['AND', 'ANDw', 'OR', 'ORw', 'AND items', 'OR items', 'item', 'eventID', 'record'].some(k => s[k] !== undefined) ||
    s.items?.length > 0 || s.itemIDs?.length > 0 || g.cls.startsWith('FlagAction_MFL_');
}
// Badges come from the nearest conditional node of each branch; relays pass through and flip on negative calls.
function nodeBadges(g, out, neg0 = false) {
  const s = g.s || {}, neg = neg0 !== /SetActive\(False\)|set_enabled\(False\)|flagUnmatching|m_ElseActions/.test(g.via), not = neg ? 'NOT ' : '';
  if (!hasCond(g)) { for (const c of g.by || []) nodeBadges(c, out, neg); return; }
  for (const k of ['AND', 'ANDw', 'OR', 'ORw']) if (s[k]) out.push([`${not}${k === 'AND' || k === 'ANDw' ? '' : 'any of '}${s[k].join(' & ')}`, 'cond']);
  if (s.items?.length) out.push([`${not}items ${s.items.join('+')} (${s.consumes ? 'consumed' : 'kept'})`, 'cond']);
  if (s.itemIDs?.length) out.push([`${not}item IDs ${s.itemIDs.join('+')} (${s.consumes ? 'consumed' : 'kept'})`, 'cond']);
  if (s['AND items']) out.push([`${not}has ${s['AND items'].join('+')}`, 'cond']);
  if (s['OR items']) out.push([`${not}has any of ${s['OR items'].join('/')}`, 'cond']);
  if (s.item) out.push([`${not}${s.equipped ? 'equips' : 'uses'} ${s.item}`, 'cond']);
  if (s.eventID !== undefined) out.push([`${not}event card ${s.eventID || '(any)'}`, 'cond']);
  if (s.record !== undefined) out.push([`${not}record ${s.record} ${s.check} ${s.count}`, 'cond']);
  if (g.cls === 'FlagAction_MFL_PhaseRangeToAction' && s.phases) out.push([`${not}loop phase ${s.phases.map(([l, h]) => l === h ? l : `${l}–${h}`).join(' or ')}`, 'cond']);
  else if (g.cls.startsWith('FlagAction_MFL_')) out.push([`${not}${g.cls.replace('FlagAction_MFL_', 'MFL ')} ${JSON.stringify(Object.fromEntries(Object.entries(s).filter(([k]) => k !== 'forceSave')))}`, 'cond']);
}
function spawnBadges(sp) {
  const out = [];
  for (const g of sp.gates) nodeBadges(g, out);
  const words = new Set();
  for (const p of [sp.path]) for (const m of p.matchAll(/\b((?:QUEST|EVENT|CARD)_[^/()]+)/g)) words.add(m[1].trim());
  for (const w of words) out.push([w, '']);
  if (/^_Debug\//.test(sp.path)) out.push(['debug object', 'off']);
  else if (!sp.gates.length && /\(off\)/.test(sp.path)) out.push(['inactive in scene, no trigger found (code may enable it)', 'off']);
  if (sp.nodrop) out.push(['spawner disables drops', 'off']);
  return dedupe(out);
}
const flatGates = gs => gs.flatMap(g => [g, ...flatGates(g.by || [])]);
const dedupe = arr => { const seen = new Set(); return arr.filter(([t]) => !seen.has(t) && seen.add(t)); };
const flagNotes = t => [...t.matchAll(/(W?F\d+)\[([^\]]+)\]/g)].flatMap(([, f, bits]) => bits.split(',').map(b => { const [bn, v] = b.split('='), l = D.flagLabels[`${f}.${bn}`]; return l && `${v === '0' ? 'not ' : ''}${l}`; })).filter(Boolean);
const badge = ([t, c]) => { const n = flagNotes(t); return `<span class="badge ${c}">${t.match(/F\d+\[/) ? linkFlags(t) : esc(t)}${n.length ? ` <span class="muted">(${esc(n.join('; '))})</span>` : ''}</span>`; };

function gateTree(gs) {
  if (!gs.length) return '';
  return `<div class="tree">${gs.map(g => `<div class="node">${code(g.cls)} on ${code(g.path)}
    <span class="muted">→ ${esc(g.via)}${g.on !== g.path ? ' on ' : ''}</span>${g.on !== g.path ? code(g.on) : ''}
    ${Object.keys(g.s || {}).length ? `<div class="small">${summaryHtml(g.s)}</div>` : ''}
    ${g.by ? `<div class="small muted">triggered by:</div>${gateTree(g.by)}` : ''}</div>`).join('')}</div>`;
}
function summaryHtml(s) {
  return Object.entries(s).map(([k, v]) => `<span class="muted">${esc(k)}:</span> ${Array.isArray(v) ? v.map(x => typeof x !== 'string' ? code(JSON.stringify(x)) : /F\d+\[/.test(x) ? linkFlags(x) : itemRef(x)).join(', ') : typeof v === 'object' ? code(JSON.stringify(v)) : itemRef(String(v))}`).join(' &nbsp; ');
}
function itemRef(x) {
  const name = x.replace(/^NOT /, '');
  if (IX.byK[name]) return `${x.startsWith('NOT ') ? 'NOT ' : ''}${a('k/' + enc(name), code(name))}`;
  if (D.items[name]) return lk.item(name);
  return code(x);
}

// ---------- pages ----------
const pages = {};
pages[''] = () => {
  const groups = [['Tower', s => /^floor\d\d$/.test(s)], ['Tower side floors', s => /^floor\d\d[a-z_]/.test(s) && !s.startsWith('floor43c')],
    ['Floor 43c loop', s => s.startsWith('floor43c')], ['Grasslands', s => s.startsWith('grasslands')], ['Underworld', s => s.startsWith('underworld')], ['Other', () => true]];
  const left = new Set(Object.keys(D.floors)); let html = '<h1>Floors</h1>';
  for (const [title, f] of groups) {
    const ss = [...left].filter(f); ss.forEach(s => left.delete(s));
    html += `<h2>${title}</h2><table class="sort"><tr><th></th><th>Scene</th><th>Name</th><th class="num">Monsters</th><th class="num">Spawns</th><th class="num">Chests</th></tr>` +
      ss.map(s => { const sp = IX.spawnsByScene[s] || []; return `<tr><td>${D.floors[s].map ? a('floor/' + enc(s), `<img class="fthumb" src="img/floor/${enc(s)}_t.jpg" alt="" loading="lazy">`) : ''}</td><td>${a('floor/' + enc(s), code(s))}</td><td>${esc(floorName(s))} <span class="muted">${esc(D.floors[s].jp || '')}</span></td><td class="num">${new Set(sp.map(x => x.e)).size}</td><td class="num">${sp.length}</td><td class="num">${(IX.chestsByScene[s] || []).length}</td></tr>`; }).join('') + '</table>';
  }
  return html;
};

pages.floor = s => {
  const f = D.floors[s]; if (!f) return notFound(s);
  const sp = IX.spawnsByScene[s] || [];
  let html = `<h1>${esc(f.n || s)} <span class="muted">${esc(f.jp || '')}</span></h1><div class="muted">${code(s)} · ${code(f.level)}${f.num != null ? ' · number ' + f.num : ''}${f.map ? ' · map ' + code(f.map) : ''}</div>`;
  if (f.map) html += `<a href="img/floor/${enc(s)}.jpg" target="_blank"><img class="fmap" src="img/floor/${enc(s)}.jpg" alt="${esc(f.n || s)} map"></a>`;
  html += `<h2>Entrances</h2>${jumpTable(IX.jumpsTo[s] || [], 'from')}<h2>Exits</h2>${jumpTable(IX.jumpsFrom[s] || [], 'to')}`;
  const usesCommon = l => l.some(x => !x.nodrop && commonShare(x.e) > 0);
  const extNote = f.external ? '<p class="small"><span class="badge off">loop floor</span> <code>MultiFloorLoopController.setupItemDropList</code> replaces this table at runtime (by loop boost level); the real lists are not extracted, so this is only the scene default.</p>' : '';
  if (f.common.length || f.external) html += usesCommon(sp)
    ? `<h2>Floor common drop <span class="muted small">(StageRoot — one table for the whole floor, <a href="#/qa/floorcommon">who rolls it</a>)</span></h2>${extNote}${listTable(f.common)}${commonUsersNote(s)}`
    : `<h2>Floor common drop <span class="badge off">UNUSED — nothing here drops from it</span></h2><p class="muted small">StageRoot has a common drop table, but no monster on this floor ever rolls it: each one has its own dropper, and either it lacks isUseCommonDrop or its own roll always gives something.</p><details><summary class="small muted">table (for reference only)</summary>${listTable(f.common)}</details>`;
  html += `<h2>Monsters by condition</h2><p class="muted small">Spawn sources are grouped by the conditions that activate them; each group lists the monsters and the items they can drop while those conditions hold. A monster appears in every group it can spawn in. <a href="#/qa/droprate">How drops work</a>. Badges are the nearest conditions in each branch of the activation chain — branches can themselves be alternatives (several triggers doing the same thing), so expand \"spawn sources\" for the exact chain. \"NOT\" = hidden when it holds; W = work flag (reset on leaving the floor).</p>`;
  const placed = Object.fromEntries(sp.filter(x => x.how === 'placed').map(x => [x.path, x]));
  html += condGroups(sp).map(([b, list], i) => {
    const byE = groupBy(list, x => x.e);
    const head = b.length ? b.map(badge).join('') : '<span class="badge free">no condition</span>';
    return `<h3 class="cgroup">${head}</h3><table class="sort"><tr><th>Monster</th><th class="num">Spawn sources</th><th>Drop</th></tr>` + Object.entries(byE).sort((x, y) => enemyName(x[0]).localeCompare(enemyName(y[0]))).map(([k, l]) => {
      const e = D.enemies[k], c = commonShare(k);
      const drop = e.drop.disabled || l.every(x => x.nodrop) ? 'none' : e.drop.kind === 'stage' ? 'floor common (every kill)' : e.drop.kind === 'fixed' ? lk.item(e.drop.item) :
        `<details><summary>own dropper, ${e.drop.lists.length} list(s)${c > 0 ? ` + floor common in ${pct(c)} of kills` : ''}</summary>${e.drop.lists.map(([n, w, ne]) => `${lk.list(n)} <span class="muted">w${w} ${ne}%</span>`).join('<br>')}${e.drop.common ? `<div class="muted">isUseCommonDrop: floor common when this roll gives nothing (${pct(emptyP(e.drop.lists))})</div>` : ''}</details>${bossFixedNote(e.drop)}`;
      const by = dedupe(l.map(x => summoner(x, placed)).filter(Boolean).map(s => [s.sp.e, s.how]));
      const note = by.map(([sk, how]) => `<div class="small muted">summoned by ${a('enemy/' + enc(sk), esc(enemyName(sk)))}${how ? ' ' + esc(how) : ''}</div>`).join('');
      return `<tr><td>${lk.enemy(k)}${e.boss ? ' <span class="badge boss">boss</span>' : ''}${note}</td><td class="num">${l.length}<details><summary class="small muted">sources</summary>${l.map(spawnDetail).join('')}</details></td><td class="small">${drop}</td></tr>`;
    }).join('') + '</table>' + groupItems(list, s, 'g' + i);
  }).join('');
  const ch = IX.chestsByScene[s] || [];
  if (ch.length) html += `<h2>Chests with own drop lists</h2><table><tr><th>Path</th><th>Lists</th><th>Conditions</th></tr>` + ch.map(c => `<tr><td>${code(c.path)}</td><td>${c.lists.map(([n, w, ne]) => `${lk.list(n)} <span class="muted small">w${w} ${ne}%</span>`).join('<br>')}</td><td>${spawnBadges(c).map(badge).join('')}${c.gates.length ? `<details><summary class="small muted">gate chain</summary>${gateTree(c.gates)}</details>` : ''}</td></tr>`).join('') + '</table>';
  const tr = IX.tradesByScene[s] || [];
  if (tr.length) html += `<h2>Item trades</h2><p class="small muted">NPCs / objects that take items, and what they give. \"(off)\" objects only appear when their conditions hold (e.g. a random pick of NPCs).</p><table><tr><th>Object</th><th>Takes</th><th>Result</th><th>Conditions</th></tr>` +
    tr.map(u => `<tr><td>${npcImg(u)}${code(u.path)}</td><td class="small">${summaryHtml(u.s)}</td><td class="small">${resHtml(u.res)}</td><td class="small">${tradeConds(u)}</td></tr>`).join('') + '</table>';
  return html;
};
// Groups spawn sources by their badge set: unconditional first, unreachable-looking (debug / inactive) last.
// A spawn triggered by a component on another monster (e.g. EnemyVitalityDecreaseToAction) joins that monster's group.
function summoner(sp, placed) {
  const g = flatGates(sp.gates).find(g => g.path !== sp.path && placed[g.path]);
  return g && { sp: placed[g.path], how: g.cls === 'EnemyVitalityDecreaseToAction' ? 'when it takes damage' : g.cls === 'EnemyController' ? '' : g.cls };
}
function condGroups(list) {
  const placed = Object.fromEntries(list.filter(x => x.how === 'placed').map(x => [x.path, x]));
  const root = sp => { const seen = new Set(); let r = sp, s; while ((s = summoner(r, placed)) && !seen.has(s.sp)) { seen.add(r); r = s.sp; } return r; };
  const m = new Map();
  for (const sp of list) { const b = spawnBadges(root(sp)), key = b.map(x => x[0]).join('|'); (m.get(key) || m.set(key, [b, []]).get(key))[1].push(sp); }
  const rank = ([b]) => !b.length ? 0 : b.some(([t]) => t === 'debug object' || t.startsWith('inactive in scene')) ? 2 : 1;
  return [...m.values()].sort((x, y) => rank(x) - rank(y));
}
function groupItems(list, scene, id) {
  const best = new Map();
  for (const [k, l] of Object.entries(groupBy(list.filter(x => !x.nodrop), x => x.e))) {
    const e = D.enemies[k]; if (e.drop.disabled) continue;
    const probs = enemyProbs(k, scene);
    for (const [iid, p] of probs) { const b = best.get(iid) || best.set(iid, { p: 0, by: [] }).get(iid); b.p = Math.max(b.p, p); b.by.push(k); }
  }
  if (!best.size) return '<p class="small muted">no drops</p>';
  const rows = [...best.entries()].sort((x, y) => y[1].p - x[1].p);
  return `<details><summary class="small">items droppable under these conditions (${rows.length})</summary><input class="filter" data-for="${id}" placeholder="filter items"><table class="sort" id="${id}"><tr><th>Item</th><th>Type</th><th class="num">Best P per kill</th><th class="num">≈ kills</th><th>Dropped by</th></tr>` +
    rows.map(([iid, { p, by }]) => `<tr><td>${lk.item(iid)}</td><td>${esc(typeName(D.items[iid]?.t))}</td><td class="num" data-v="${p}">${pct(p)}</td><td class="num" data-v="${1 / p}">${kills(p)}</td><td class="small">${by.map(k => a('enemy/' + enc(k), esc(enemyName(k)))).join(', ')}</td></tr>`).join('') + '</table></details>';
}
function condCell(list) {
  const sets = new Map();
  for (const sp of list) { const b = spawnBadges(sp); const key = b.map(x => x[0]).join('|'); if (!sets.has(key)) sets.set(key, b); }
  return [...sets.values()].map(b => `<div>${b.length ? b.map(badge).join('') : '<span class="badge free">no condition</span>'}</div>`).join('<div class="small muted">or</div>') +
    `<details><summary class="small muted">spawn sources (${list.length})</summary>${list.map(spawnDetail).join('')}</details>`;
}
function spawnDetail(sp) {
  return `<div class="node small">${code(sp.how)} ${code(sp.path)}${sp.via ? ` <span class="muted">${esc(sp.via)}</span>` : ''}${sp.w ? ` · weight ${sp.w[0]}/${sp.w[1]} (${pct(sp.w[0] / sp.w[1])})` : ''}${sp.count ? ` · count ${sp.count[0]}–${sp.count[1]}` : ''}${sp.nodrop ? ' · <span class="badge off">drops disabled</span>' : ''}
    ${spawnBadges(sp).map(badge).join('')}${gateTree(sp.gates)}</div>`;
}
function commonUsersNote(s) {
  const ks = [...new Set((IX.spawnsByScene[s] || []).filter(x => !x.nodrop && commonShare(x.e) > 0).map(x => x.e))];
  return `<div class="small muted">${ks.length ? 'rolled by: ' + ks.map(k => a('enemy/' + enc(k), esc(enemyName(k))) + (commonShare(k) < 1 ? ` (${pct(commonShare(k))} of kills)` : '')).join(', ') : '<span class="badge off">UNUSED</span> no monster on this floor uses it'}${D.floors[s]?.external ? ' · loop floor: replaced at runtime' : ''}</div>`;
}
function jumpTable(js, dir) {
  if (!js.length) return '<p class="muted">none</p>';
  return `<table><tr><th>${dir === 'from' ? 'From' : 'To'}</th><th>Jump object</th><th>Conditions</th></tr>` + js.map(j => `<tr><td>${lk.floor(dir === 'from' ? j.scene : j.to)} <span class="muted small">entry ${j.entry}</span></td><td>${code(j.path)}</td><td>${spawnBadges(j).map(badge).join('')}${j.gates.length ? `<details><summary class="small muted">gate chain</summary>${gateTree(j.gates)}</details>` : ''}</td></tr>`).join('') + '</table>';
}
function listTable(lists) {
  if (!lists.length) return '<p class="muted">none</p>';
  return `<table class="sort"><tr><th>List</th><th class="num">Weight</th><th class="num">Share</th><th class="num">notEmpty %</th><th class="num">P(list drops)</th><th class="num">Entries</th></tr>` +
    listShares(lists).map(l => `<tr><td>${lk.list(l.n)}</td><td class="num">${l.w}/${l.W}</td><td class="num">${pct(l.w / l.W)}</td><td class="num">${l.ne}</td><td class="num">${pct(l.p)}</td><td class="num">${IX.listLen[l.n] ?? '?'}</td></tr>`).join('') + '</table>';
}
function probTable(m, id) {
  const rows = [...m.entries()].sort((x, y) => y[1] - x[1]);
  return `<input class="filter" data-for="${id}" placeholder="filter items"><table class="sort" id="${id}"><tr><th>Item</th><th>Type</th><th class="num">P per kill</th><th class="num">≈ kills</th></tr>` +
    rows.map(([iid, p]) => `<tr><td>${lk.item(iid)}</td><td>${esc(typeName(D.items[iid]?.t))}</td><td class="num" data-v="${p}">${pct(p)}</td><td class="num" data-v="${1 / p}">${kills(p)}</td></tr>`).join('') + '</table>';
}

pages.enemy = k => {
  const e = D.enemies[k]; if (!e) return notFound(k);
  let html = `<h1>${mobImg(k, 'mob big')}${esc(e.n || k)} <span class="muted">${esc(e.jp || '')}</span>${e.boss ? ' <span class="badge boss">boss</span>' : ''}</h1><div class="muted">prefab ${code(e.go)}${k !== e.go ? ' · variant ' + code(k) : ''}</div>`;
  html += '<h2>Stats</h2><div class="kv">' + Object.entries(e.stats).map(([s, v]) => `<div>${esc(s)}</div><div>${esc(v)}</div>`).join('') + '</div>';
  html += `<h2>Drops</h2>`;
  if (e.drop.disabled) html += '<p><span class="badge off">isForceDisableDrop</span></p>';
  if (e.drop.kind === 'lists') {
    const c = commonShare(k), scenes = [...new Set((IX.spawnsByEnemy[k] || []).map(s => s.scene))];
    html += `<p class="muted small">${code(e.drop.cls)} — one roll per kill: pick a list by weight, drop only if rand×100 ≤ notEmpty, then a uniform entry of that list. <a href="#/qa/droprate">How drops work</a></p>${bossFixedNote(e.drop)}${listTable(e.drop.lists)}`;
    if (e.drop.common) html += `<p><span class="badge cond">isUseCommonDrop</span> when this roll gives nothing (${pct(emptyP(e.drop.lists))} of kills) the <b>floor common drop</b> of the floor is rolled too.${c > 0 ? '' : ' Every list here always drops, so that never happens.'}</p>`;
    html += c > 0 && scenes.length ? scenes.map((s, i) => `<h3>Items on ${lk.floor(s)}</h3>${probTable(enemyProbs(k, s), 'pt' + i)}`).join('') : `<h3>Items</h3>${probTable(itemProbs(e.drop.lists), 'pt')}`;
  } else if (e.drop.kind === 'fixed') html += `<p>Fixed drop: ${lk.item(e.drop.item)}</p>`;
  else {
    const scenes = [...new Set((IX.spawnsByEnemy[k] || []).map(s => s.scene))];
    html += `<p>No own dropper — uses the <b>floor common drop</b> of the floor it spawns on: ${scenes.map(s => lk.floor(s)).join(', ') || 'none'}</p>` +
      scenes.map(s => `<details><summary>${code(s)} items</summary>${probTable(itemProbs(D.floors[s].common), 'pt_' + s)}</details>`).join('');
  }
  if (e.sod?.length) html += `<h2>Spawns on death</h2>${e.sod.map(lk.enemy).join('<br>')}`;
  if (IX.spawnedOnDeath[k]) html += `<h2>Spawned when these die</h2>${IX.spawnedOnDeath[k].map(lk.enemy).join('<br>')}`;
  const sp = IX.spawnsByEnemy[k] || [];
  html += `<h2>Appears on</h2>` + (sp.length ? `<table class="sort"><tr><th>Floor</th><th class="num">Sources</th><th>Conditions</th></tr>` + Object.entries(groupBy(sp, s => s.scene)).map(([s, list]) => {
    return `<tr><td>${lk.floor(s)}</td><td class="num">${list.length}</td><td>${condCell(list)}</td></tr>`;
  }).join('') + '</table>' : '<p class="muted">not found in any scene (may be spawned only at runtime or by another monster)</p>');
  return html;
};

pages.list = n => {
  const l = D.lists[n]; if (!l) return notFound(n);
  const len = IX.listLen[n];
  let html = `<h1>${code(n)}</h1><p class="muted">${len} entries, ${Object.keys(l).length} distinct. A roll from this list picks one entry uniformly.</p>`;
  html += `<input class="filter" data-for="lt" placeholder="filter items"><table class="sort" id="lt"><tr><th>Item</th><th>Type</th><th class="num">Count</th><th class="num">Share</th></tr>` +
    Object.entries(l).sort((x, y) => y[1] - x[1]).map(([id, c]) => `<tr><td>${lk.item(id)}</td><td>${esc(typeName(D.items[id]?.t))}</td><td class="num">${c}</td><td class="num" data-v="${c / len}">${pct(c / len)}</td></tr>`).join('') + '</table>';
  const us = IX.listUsers[n] || [];
  html += `<h2>Used by</h2>` + (us.length ? `<table class="sort"><tr><th>User</th><th class="num">Weight</th><th class="num">notEmpty %</th></tr>` + us.map(u => `<tr><td>${u.t === 'enemy' ? lk.enemy(u.k) : u.t === 'floor' ? 'floor common: ' + lk.floor(u.s) + commonUsersNote(u.s) : 'chest ' + code(u.path) + ' on ' + lk.floor(u.s)}</td><td class="num">${u.w}</td><td class="num">${u.ne}</td></tr>`).join('') + '</table>' : '<p class="muted">not referenced by any monster, floor or chest dropper (may be used from code, e.g. events / exchanges)</p>');
  return html;
};

pages.item = id => {
  const it = D.items[id]; if (!it) return notFound(id);
  let html = `<h1>${icon(id, 'icon big')}${esc(it.n)} <span class="muted">${esc(it.jp || '')}</span></h1><div class="kv"><div>ID</div><div>${code(id)}</div><div>Type</div><div>${esc(typeName(it.t))}</div><div>Internal name</div><div>${it.k ? a('k/' + enc(it.k), code(it.k)) : '—'}</div><div>Base item</div><div>${it.b ? lk.item(it.b) : '—'}</div><div>Description</div><div>${esc(it.d || '')}</div></div>`;
  const same = (IX.byK[it.k] || []).filter(([i]) => i !== id);
  if (it.s) {
    const per = Object.entries(it.s);
    const uniq = new Set(per.map(([, v]) => JSON.stringify(v))).size === 1;
    html += `<h2>Stats &amp; effect</h2>` + (uniq ? per.slice(0, 1) : per).map(([cl, st]) => `${uniq ? '' : `<h3>${esc(cl)}</h3>`}<table>${statsTable(st)}</table>` +
      (st.addon ? `<div>Effect ${addonLink(st.addon)}: ${explainAddon(D.addons[st.addon])}</div>` : '') +
      (st.addonActive ? `<div>Active effect ${addonLink(st.addonActive)}: ${explainAddon(D.addons[st.addonActive])}</div>` : '') +
      (st.text ? `<div class="small muted">${esc(st.text)}</div>` : '')).join('') + '<p class="small muted">Units: <a href="#/qa/stacking">how stats combine</a>, <a href="#/qa/special">Special cooldown</a>, <a href="#/qa/growth">kill/EXP growth</a>.</p>';
  }
  if (same.length) html += `<p class="badge cond">Shares internal name ${code(it.k)} with: ${same.map(([i]) => lk.item(i)).join(', ')} — name-based item checks accept any of them.</p>`;
  html += `<h2>In drop lists</h2>` + ((IX.itemLists[id] || []).length ? `<table class="sort"><tr><th>List</th><th class="num">Count</th><th class="num">Share</th></tr>` + IX.itemLists[id].map(([n, c]) => `<tr><td>${lk.list(n)}</td><td class="num">${c}</td><td class="num">${pct(c / IX.listLen[n])}</td></tr>`).join('') + '</table>' : '<p class="muted">none</p>');
  const rows = [];
  for (const k of Object.keys(D.enemies)) {
    const e = D.enemies[k], scenes = [...new Set((IX.spawnsByEnemy[k] || []).map(x => x.scene))];
    if (e.drop.bossFixed?.item === id) rows.push([k, null, 1, 'while its boss flag condition holds (e.g. first kill)']);
    if (commonShare(k) > 0) {
      const own = e.drop.kind === 'lists' ? itemProbs(e.drop.lists).get(id) || 0 : 0;
      for (const s of scenes) { const p = enemyProbs(k, s).get(id); if (p) rows.push([k, p > own ? s : null, p]); }
    } else { const p = enemyProbs(k, null).get(id); if (p) rows.push([k, null, p]); }
  }
  rows.sort((x, y) => y[2] - x[2]);
  html += `<h2>Dropped by monsters</h2><p class="small muted">Per kill, without a seasonal event. <a href="#/qa/droprate">How drops work</a> · <a href="#/qa/findgear">how to use this table</a></p>` + (rows.length ? `<input class="filter" data-for="db" placeholder="filter"><table class="sort" id="db"><tr><th>Monster</th><th>Via floor common drop</th><th>Appears on</th><th class="num">P per kill</th><th class="num">≈ kills</th></tr>` +
    rows.map(([k, s, p, note]) => `<tr><td>${lk.enemy(k)}${note ? `<div class="small muted">${esc(note)}</div>` : ''}</td><td>${s ? lk.floor(s) : ''}</td><td class="small">${[...new Set((IX.spawnsByEnemy[k] || []).map(x => x.scene))].map(x => a('floor/' + enc(x), code(x))).join(' ')}</td><td class="num" data-v="${p}">${pct(p)}</td><td class="num" data-v="${1 / p}">${kills(p)}</td></tr>`).join('') + '</table>' : '<p class="muted">none</p>');
  const sea = Object.entries(D.seasonal || {}).map(([ev, x]) => [ev, x, itemProbs(x.lists).get(id)]).filter(x => x[2]);
  if (sea.length) html += `<h2>Seasonal bonus roll</h2><p class="small muted">During these dates, any drop roll that gives nothing gets a second roll on the season's list (<a href="#/qa/seasonal">details</a>).</p><table><tr><th>Season</th><th>Dates</th><th class="num">P per empty roll</th></tr>` +
    sea.map(([ev, x, p]) => `<tr><td>${code(ev)}</td><td>${x.dates ? `${x.dates[0]}/${x.dates[1]} – ${x.dates[2]}/${x.dates[3]}` : '?'}</td><td class="num">${pct(p)}</td></tr>`).join('') + '</table>';
  const ch = D.chests.filter(c => itemProbs(c.lists).get(id));
  if (ch.length) html += `<h2>Chests</h2><table><tr><th>Floor</th><th>Chest</th><th class="num">P per open</th></tr>` + ch.map(c => `<tr><td>${lk.floor(c.scene)}</td><td>${code(c.path)}</td><td class="num">${pct(itemProbs(c.lists).get(id))}</td></tr>`).join('') + '</table>';
  const sold = IX.shopsSelling[id] || [];
  if (sold.length) html += `<h2>Sold in shops</h2><p class="small muted">A shop always stocks its \"always\" rows and picks up to N random rows from its pool each time it opens.</p><table class="sort"><tr><th>Floor</th><th>Shop</th><th>Stock</th><th class="num">Price</th></tr>` +
    sold.map(([i, r]) => { const sh = D.shops[i]; return `<tr><td>${sh.scene ? lk.floor(sh.scene) : ''}</td><td><b>${esc(sh.name)}</b> ${code(sh.path)}</td><td>${r.nec ? 'always' : `random (up to ${sh.random} of ${shopStock(sh).pool.length})`}</td><td class="num" data-v="${r.price}">${r.price.toLocaleString()} G</td></tr>`; }).join('') + '</table>';
  html += usesTable([...(D.itemUses[it.k] || []), ...(D.itemUses['id:' + id] || [])]);
  return html;
};
pages.k = k => {
  const ids = IX.byK[k] || [];
  return `<h1>Internal item name ${code(k)}</h1><p>Name-based checks (${code('itemNameAry')}, ${code('itemName')}) match the internal name, so all of these count:</p><ul>${ids.map(([i]) => `<li>${lk.item(i)}</li>`).join('')}</ul>` + usesTable(D.itemUses[k] || []);
};
function usesTable(us) {
  return `<h2>Used by scene objects</h2>` + (us.length ? `<p class="small muted">Result = what the object enables after taking the items (chest, shop, monster, door). Conditions = what makes the object itself appear; \"NOT\" = hidden while it holds.</p><table><tr><th>Floor</th><th>Object</th><th>Takes</th><th>Result</th><th>Conditions</th></tr>` +
    us.map(u => `<tr><td>${lk.floor(u.scene)}</td><td>${npcImg(u)}${code(u.path)}<div class="small muted">${esc(u.cls)}</div></td><td class="small">${summaryHtml(u.s)}</td><td class="small">${resHtml(u.res)}</td><td class="small">${tradeConds(u)}</td></tr>`).join('') + '</table>' : '<p class="muted">none</p>');
}
const npcImg = u => u.img ? `<img class="mob" src="img/mob/${enc(u.img)}.png" alt="" loading="lazy">` : '';
const tradeConds = u => {
  const b = spawnBadges({ path: u.path, gates: u.gates || [] });
  if (/\(off\)/.test(u.path) && u.gates?.length && !flatGates(u.gates).some(g => /SetActive\(True\)|set_enabled\(True\)/.test(g.via))) b.push(['inactive in scene, no trigger found (code may enable it)', 'off']);
  return (b.length ? b.map(badge).join('') : '<span class="badge free">no condition</span>') + (u.gates?.length ? `<details><summary class="small muted">gate chain</summary>${gateTree(u.gates)}</details>` : '');
};
function resHtml(res) {
  if (!res?.length) return '<span class="muted">nothing found (flags or code only)</span>';
  return res.map(r => r.chest ? `chest: ${lk.item(r.chest)}` : r.lists ? `chest: ${r.lists.map(([n, w, ne]) => `${lk.list(n)} <span class="muted">w${w} ${ne}%</span>`).join(', ')}` :
    r.shop !== undefined ? shopHtml(r.shop) : r.enemy ? `monster: ${lk.enemy(r.enemy)}` : r.jump ? `door to ${lk.floor(r.jump)} <span class="muted">entry ${r.entry}</span>` :
    r.set ? `sets ${r.set.map(linkFlags).join(', ')}` : code(JSON.stringify(r))).map(x => `<div>${x}</div>`).join('');
}
// ItemLiblary.getShopItems: every Necessary row in the rank range, plus up to randomItemCount picks from the Marketing pool, both filtered by itemTypes.
function shopStock(sh) {
  const rows = (D.shopItems || []).filter(([, rank, t]) => rank >= sh.rank[0] && rank <= sh.rank[1] && (t & sh.types))
    .map(([id, rank, t, price, sale, nec]) => ({ id, rank, nec, price: sh.sale ? Math.round(price * (sale > 0 ? sale : 1)) : price }));
  return { nec: rows.filter(r => r.nec), pool: rows.filter(r => !r.nec) };
}
const priced = r => `${lk.item(r.id)} <span class="muted">${r.price.toLocaleString()} G</span>`;
function shopHtml(i) {
  const sh = D.shops[i], st = shopStock(sh);
  return `shop <b>${esc(sh.name)}</b> <span class="muted">rank ${sh.rank[0] === sh.rank[1] ? sh.rank[0] : sh.rank.join('–')} · ${esc(typeName(sh.types))}</span>` +
    (st.nec.length ? `<div>always:<br>${st.nec.map(priced).join("<br>")}</div>` : '') +
    (st.pool.length && sh.random ? `<details><summary>up to ${sh.random} random of ${st.pool.length}</summary>${st.pool.map(priced).join('<br>')}</details>` : '');
}

pages.flag = f => {
  const fl = D.flags[f] || { set: [], check: [] };
  const lab = D.flagLabels[f];
  const row = x => `<tr><td>${lk.floor(x.scene)}</td><td>${code(x.cls)}</td><td>${code(x.path)}</td><td>${x.k ? code(x.k) + ' ' : ''}= ${x.v}${x.note ? ' <span class="muted">' + esc(x.note) + '</span>' : ''}</td></tr>`;
  return `<h1>${code(f)}</h1>${lab ? `<p>${esc(lab)}</p>` : ''}<p class="muted small">${f.startsWith('W') ? 'Work (temporary) flag — reset when leaving the floor.' : 'Saved flag.'} Bit numbering follows the game's ${code('useBitN / flagN')} fields.</p>
    <h2>Set by (${fl.set.length})</h2><table class="sort"><tr><th>Floor</th><th>Component</th><th>Object</th><th>Value</th></tr>${fl.set.map(row).join('')}</table>
    <h2>Checked by (${fl.check.length})</h2><table class="sort"><tr><th>Floor</th><th>Component</th><th>Object</th><th>Value</th></tr>${fl.check.map(row).join('')}</table>`;
};

pages.enemies = () => `<h1>Monsters</h1><input class="filter" data-for="et" placeholder="filter"><table class="sort" id="et"><tr><th>Monster</th><th>Boss</th><th>Drop</th><th class="num">Floors</th></tr>` +
  Object.entries(D.enemies).sort((x, y) => enemyName(x[0]).localeCompare(enemyName(y[0]))).map(([k, e]) => `<tr><td>${lk.enemy(k)}</td><td>${e.boss ? 'boss' : ''}</td><td>${e.drop.kind}${e.drop.kind === 'lists' ? ' (' + e.drop.lists.length + ')' : ''}${e.drop.kind === 'lists' && commonShare(k) > 0 ? ' + common' : ''}</td><td class="num">${new Set((IX.spawnsByEnemy[k] || []).map(s => s.scene)).size}</td></tr>`).join('') + '</table>';
pages.lists = () => `<h1>Drop lists</h1><input class="filter" data-for="ltab" placeholder="filter"><table class="sort" id="ltab"><tr><th>List</th><th class="num">Entries</th><th class="num">Distinct</th><th class="num">Users</th></tr>` +
  Object.keys(D.lists).sort().map(n => `<tr><td>${lk.list(n)}</td><td class="num">${IX.listLen[n]}</td><td class="num">${Object.keys(D.lists[n]).length}</td><td class="num">${(IX.listUsers[n] || []).length}</td></tr>`).join('') + '</table>';
pages.items = () => `<h1>Items</h1><input class="filter" data-for="itab" placeholder="filter"><table class="sort" id="itab"><tr><th>Item</th><th>Type</th><th>Internal name</th><th class="num">Lists</th></tr>` +
  Object.entries(D.items).map(([id, it]) => `<tr><td>${lk.item(id)}</td><td>${esc(typeName(it.t))}</td><td>${it.k ? code(it.k) : ''}</td><td class="num">${(IX.itemLists[id] || []).length}</td></tr>`).join('') + '</table>';
pages.flags = () => `<h1>Flags</h1><p class="muted small">${code('F12.b14')} = saved flag 12 bit 14; ${code('WF12.b14')} = work (per-visit) flag.</p><input class="filter" data-for="ftab" placeholder="filter"><table class="sort" id="ftab"><tr><th>Flag</th><th>Label</th><th class="num">Set by</th><th class="num">Checked by</th></tr>` +
  Object.keys(D.flags).sort((x, y) => x.localeCompare(y, undefined, { numeric: true })).map(f => `<tr><td>${lk.flag(f)}</td><td>${esc(D.flagLabels[f] || '')}</td><td class="num">${D.flags[f].set.length}</td><td class="num">${D.flags[f].check.length}</td></tr>`).join('') + '</table>';

pages.search = q => {
  q = q.trim(); const ql = q.toLowerCase(); if (!ql) return '<p>Type something to search.</p>';
  const has = (...xs) => xs.some(x => x && String(x).toLowerCase().includes(ql));
  const sec = (title, rows) => rows.length ? `<h2>${title} (${rows.length})</h2><div class="grid">${rows.slice(0, 200).map(r => `<div>${r}</div>`).join('')}</div>` : '';
  let html = `<h1>Search: ${code(q)}</h1>`;
  html += sec('Floors', Object.keys(D.floors).filter(s => has(s, D.floors[s].n, D.floors[s].jp)).map(lk.floor));
  html += sec('Monsters', Object.keys(D.enemies).filter(k => has(k, D.enemies[k].n, D.enemies[k].jp)).map(lk.enemy));
  html += sec('Drop lists', Object.keys(D.lists).filter(n => has(n)).map(lk.list));
  html += sec('Items', Object.keys(D.items).filter(id => has(id, D.items[id].n, D.items[id].jp, D.items[id].k)).map(lk.item));
  html += sec('Q&A', QA.filter(x => has(x.q, x.a, x.refs.join(' '))).map(x => a('qa/' + x.id, esc(x.q))));
  html += sec('Item effects', Object.keys(D.addons).filter(n => has(n, D.addons[n].nonParamText_en)).map(addonLink));
  html += sec('Flags', Object.keys(D.flags).filter(f => has(f, D.flagLabels[f])).map(lk.flag));
  const pathHits = {};
  const scan = (scene, label, strs) => { if (strs.some(x => has(x))) (pathHits[scene] ||= new Set()).add(label); };
  for (const s of D.spawns) scan(s.scene, `${enemyName(s.e)} — ${s.path}`, [s.path, s.via, ...flatGates(s.gates).flatMap(g => [g.path, g.cls, g.on, JSON.stringify(g.s)])]);
  for (const j of D.jumps) scan(j.scene, `jump → ${j.to} — ${j.path}`, [j.path, ...flatGates(j.gates).flatMap(g => [g.path, g.cls, JSON.stringify(g.s)])]);
  for (const [k, us] of Object.entries(D.itemUses)) for (const u of us) scan(u.scene, `${u.cls} — ${u.path}`, [u.path, u.cls]);
  const ph = Object.entries(pathHits);
  if (ph.length) html += `<h2>Scene objects / code keywords (${ph.length} floors)</h2>` + ph.map(([s, set]) => `<details><summary>${lk.floor(s)} <span class="muted">(${set.size})</span></summary><div class="small">${[...set].slice(0, 100).map(x => code(x)).join('<br>')}</div></details>`).join('');
  return html;
};

function notFound(x) { return `<p>Not found: ${code(x)}</p>`; }

// ---------- item stats & addon effects ----------
const STAT_NOTE = {
  special: v => `${v > 0 ? '+' : ''}${Math.round(v * 0.0416)} s Special cooldown`,
  reflect: v => `${Math.round(v * 100)}% damage reflection`, leech: v => `${Math.round(v * 100)}% leech`,
  speed: v => `move speed ${v > 0 ? '+' : ''}${v}`, attackTime: v => `${v > 0 ? 'slower' : 'faster'} swing by ${Math.abs(v)}/30 s`,
  specialDamageAmp: v => `Special damage ×${v > 0 ? '+' : ''}${v}`, experience_incomeAmp: v => `EXP +${Math.round(v * 100)}%`,
  sa_vitality_charge: v => `restores ${v} HP on use`, duration: v => `lasts ${v} s`,
};
function statsTable(s) {
  return Object.entries(s).filter(([k]) => !['addon', 'addonActive', 'text'].includes(k)).map(([k, v]) => {
    const m = k.match(/^(\w+)_(killOn|expOn)$/);
    let note = STAT_NOTE[k]?.(v) || '';
    if (m) {
      const per = s[`${k}_${m[2] === 'killOn' ? 'killMax' : 'expMax'}`], what = m[2] === 'killOn' ? 'kills' : 'EXP';
      const val = `${v > 0 ? '+' : ''}${v} ${m[1]}${m[1] === 'special' ? ` (${Math.round(v * 0.0416)} s)` : ''}`;
      note = per ? `${val}, linear in lifetime ${what}, full at ${Math.abs(v * per).toLocaleString()} ${what}` : `${val} in full as soon as lifetime ${what} > 0 (no per-point value)`;
    }
    if (/_(killMax|expMax)$/.test(k)) return '';
    return `<tr><td>${code(k)}</td><td class="num">${esc(v)}</td><td class="small muted">${esc(note)}</td></tr>`;
  }).join('');
}
const BOOST = ['STR', 'DEF', 'DEX', 'VIT', 'Leech (Vitality on Hit)', 'Damage Reflection', 'Walk Speed', 'Range', 'Attack time (lower = faster)', 'Special cooldown', 'Special damage', 'Heal Speed (lower = faster)', 'EXP income', 'Projectiles'];
const CLASS3 = (o, base) => o[base] > 0 ? `${o[base]}` : `Sword ${o[base + 'ForSword']} / Axe ${o[base + 'ForAxe']} / Dagger ${o[base + 'ForDagger']}`;
function effectName(p) { return /lightning/.test(p) ? 'lightning' : /fire/.test(p) ? 'fire' : /mimic/.test(p) ? 'a Mimic' : 'a splash hit'; }
function explainSub(s) {
  if (!s) return 'no sub-effect (description only)';
  const amp = a => a === 1 ? 'your damage' : `${a}× your damage`;
  switch (s.cls) {
    case 'ItemAddonSubProc_DirectLongRangeAttack':
      return `hit up to <b>${s.targetCountMax}</b> random enemies within <b>${s.range}</b> of you${s.isExceptPlayerTarget ? ' (not the current target)' : ''} with ${effectName(s.effectPrefab || '')} for ${amp(s.damageAmp)}${s.isSpecialAttack ? ' as a Special Attack' : ''} — fresh roll − DEF, no reflect/leech/procs <a href="#/qa/splash">(?)</a>`;
    case 'ItemAddonSubProc_MissileLauncher':
      return `throw ${code(s.missilePrefab || 'projectile')} at up to <b>${s.targetCountMax} + (Projectiles − 1)</b> enemies within <b>${s.range}</b>${s.isExceptPlayerTarget ? ' (not the current target)' : ''} for ${amp(s.damageAmp)} <a href="#/qa/missile">(?)</a>`;
    case 'ItemAddonSubProc_MoreAttack': return `hit the same target <b>${s.addAttackCount}</b> more time(s) (full normal hit; a kill by it gives no EXP) <a href="#/qa/double">(?)</a>`;
    case 'ItemAddonSubProc_Heal': {
      const parts = [s.heal > 0 && `${s.heal} HP`, s.healPercent > 0 && `${s.healPercent}% of max VIT`, s.healByPercentDamage > 0 && `${s.healByPercentDamage}% of the damage`].filter(Boolean).join(' + ');
      return s.healPerSec ? `add ${parts} to a heal pool (cap ${s.totalHealLimitPercent}% of max VIT) that heals ${s.healPerSec} HP/s; leftover is lost at full HP <a href="#/qa/regen">(?)</a>` : `heal ${parts} instantly`;
    }
    case 'ItemAddonSubProc_DamageReduce': return `if the hit is &gt; ${s.damageUnderLimit}: reduce it by DEF × ${s.reductionRateMin}–${s.reductionRateMax}% (not below ${s.damageUnderLimit}) <a href="#/qa/absorb">(?)</a>`;
    case 'ItemAddonSubProc_StatsBoost': {
      const st = BOOST[s.boostParam] || `param ${s.boostParam}`;
      const how = s.maxBoost >= 100 ? `×${s.maxBoost}% (base part)` : s.maxBoost === 0 ? (s.boostParam === 9 ? '= 0 (No Delay)' : '×0') : `×${s.maxBoost}% (total)`;
      return `<b>${st} ${how}</b> ${s.duration ? `for ${s.duration} s` : 'while active'} (doesn't stack with itself) <a href="#/qa/stacking">(?)</a>`;
    }
    case 'ItemAddonSubProc_chargeSpecial': return s.charge >= 180 ? 'reset the Special Attack cooldown' : `Special Attack cooldown −${s.charge} s`;
    case 'ItemAddonSubProc_ProcCountToSubProc': return `count triggers; every <b>${CLASS3(s, 'chargeMax')}</b> → ${explainSub(s.subProc)} <a href="#/qa/charge">(?)</a>`;
    case 'ItemAddonSubProc_MoreAttackOrProcByCharge':
      return `accumulate damage; at <b>${s.maxChargeVitalityPercent > 0 && !(s.maxChargeDamage > 0) ? s.maxChargeVitalityPercent + '% of max VIT' : CLASS3(s, 'maxChargeDamage')}</b> → ${explainSub(s.subProc)} <a href="#/qa/charge">(?)</a>`;
  }
  return code(s.cls);
}
function explainAddon(a) {
  if (!a) return '';
  const pct = a.procPercent >= 100 ? '' : `${a.procPercent}% chance `;
  let when;
  switch (a.cls) {
    case 'ItemAddonEquip_Proc_Attack':
      when = `${pct}${['when you hit', 'when you kill', 'when an enemy dies from your reflection'][a.procType] || 'on trigger'}${['', ' with a normal attack', ' with a Special Attack'][a.attackType] || ''}`; break;
    case 'ItemAddonEquip_Proc_DamageTaken': when = `${pct}when you take ≥ ${a.damageUnderLimit} damage${a.isForceJudgeEvent ? ' (any source)' : ''}`; break;
    case 'ItemAddonEquip_Proc_DamageMathFinal': when = `${pct}on every hit you take${a.isForceJudgeEvent ? ' (any source)' : ''}`; break;
    case 'ItemAddonEquip_Proc_SpecialCD': when = 'while your Special Attack is cooling down'; break;
    default: when = code(a.cls);
  }
  return `<div>${when}: ${explainSub(a.subProc)}</div>${a.nonParamText_en ? `<div class="small muted">in-game: ${esc(a.nonParamText_en)}</div>` : ''}`;
}
const addonLink = n => a('addon/' + enc(n), code(n));

pages.addon = n => {
  const ad = D.addons[n]; if (!ad) return notFound(n);
  const users = Object.entries(D.items).filter(([, it]) => Object.values(it.s || {}).some(s => s.addon === n || s.addonActive === n));
  return `<h1>${code(n)}</h1><h2>Effect</h2>${explainAddon(ad)}<h2>Items (${users.length})</h2>${users.map(([id, it]) => lk.item(id) + ` <span class="small muted">${Object.entries(it.s).filter(([, s]) => s.addon === n).map(([c]) => c).join(', ')}</span>`).join('<br>')}
    <h2>Raw parameters</h2><pre class="small">${esc(JSON.stringify(ad, null, 1))}</pre>`;
};

pages.qa = id => {
  const cats = [...new Set(QA.map(x => x.cat))];
  let html = `<h1>Q&amp;A — game mechanics</h1><p class="muted small">Derived from the decompiled game code (method names in <code>refs</code>). Formulas use totals of each stat after all equipment and buffs.</p>
    <input class="filter" id="qaf" placeholder="filter questions">`;
  html = html.replace('<input', `<p class="small">Verified against APK <b>v${esc(window.QA_VERSION)}</b>.${D.meta?.versionName && D.meta.versionName !== window.QA_VERSION ? ` <span class="badge off">The data on this site is from v${esc(D.meta.versionName)}; these answers have not been re-checked for it.</span>` : ''}</p><input`);
  html += cats.map(c => `<h2>${esc(c)}</h2>` + QA.filter(x => x.cat === c).map(x => `<details class="qa" id="qa-${x.id}"${x.id === id ? ' open' : ''}><summary><b>${x.q}</b></summary>${x.a}<div class="small muted">refs: ${x.refs.map(code).join(', ')} · <a href="#/qa/${x.id}">link</a></div></details>`).join('')).join('');
  html += `<h2>Item effect catalogue (${Object.keys(D.addons).length})</h2><input class="filter" data-for="adt" placeholder="filter effects"><table id="adt"><tr><th>Addon</th><th>Effect</th></tr>` +
    Object.keys(D.addons).sort().map(n => `<tr><td>${addonLink(n)}</td><td class="small">${explainAddon(D.addons[n])}</td></tr>`).join('') + '</table>';
  return html;
};


// ---------- table helpers ----------
function enhance() {
  for (const t of $app.querySelectorAll('table.sort')) {
    const head = t.rows[0];
    [...head.cells].forEach((th, i) => th.onclick = () => {
      const rows = [...t.rows].slice(1), dir = th.dataset.dir === 'asc' ? -1 : 1; th.dataset.dir = dir === 1 ? 'asc' : 'desc';
      const val = r => { const c = r.cells[i]; const v = c?.dataset.v ?? c?.textContent.replace(/[,%]/g, ''); const n = parseFloat(v); return isNaN(n) || !/^[\d.\-e+]+$/i.test(String(v).trim().split('/')[0]) ? (c?.textContent || '') : n; };
      rows.sort((x, y) => { const p = val(x), q = val(y); return (typeof p === 'number' && typeof q === 'number' ? p - q : String(p).localeCompare(String(q))) * dir; });
      rows.forEach(r => t.tBodies[0].appendChild(r));
    });
  }
  const qf = document.getElementById('qaf');
  if (qf) qf.oninput = () => { const q = qf.value.toLowerCase(); for (const d of $app.querySelectorAll('details.qa')) { const hit = !q || d.textContent.toLowerCase().includes(q); d.style.display = hit ? '' : 'none'; d.open = !!q && hit; } };
  for (const inp of $app.querySelectorAll('input.filter[data-for]')) inp.oninput = () => {
    const t = document.getElementById(inp.dataset.for), q = inp.value.toLowerCase();
    [...t.rows].slice(1).forEach(r => r.style.display = r.textContent.toLowerCase().includes(q) ? '' : 'none');
  };
}

function render() {
  const h = location.hash.replace(/^#\/?/, '');
  const i = h.indexOf('/');
  const [p, arg] = i < 0 ? [h, ''] : [h.slice(0, i), decodeURIComponent(h.slice(i + 1))];
  const page = pages[p] || pages[''];
  $app.innerHTML = page(arg);
  if (p === 'search') document.getElementById('q').value = arg;
  enhance();
  const el = p === 'qa' && arg && document.getElementById('qa-' + arg);
  if (el) el.scrollIntoView(); else window.scrollTo(0, 0);
}
document.getElementById('search').onsubmit = e => { e.preventDefault(); location.hash = '#/search/' + enc(document.getElementById('q').value); };
window.onhashchange = render;
function showVersion() {
  const m = D.meta || {};
  const v = m.versionName ? `v${m.versionName} (${m.versionCode})` : 'unknown version';
  const ver = document.getElementById('ver'), foot = document.getElementById('foot');
  if (ver) ver.textContent = `APK ${v}`;
  if (foot) foot.innerHTML = `All data and Q&amp;A are from <b>${esc(m.package || 'com.SmokymonkeyS.Triglav')} ${esc(v)}</b>` +
    ` (Unity ${esc(m.unity || '?')}, base.apk sha256 <code>${esc((m.sha256 || '?').slice(0, 16))}…</code>, extracted ${esc(m.extracted || '?')}).` +
    ` Later game updates may change drops, stats and formulas.`;
}
fetch('data.json?v=' + (window.BUILD || '')).then(r => r.json()).then(d => { D = d; buildIndexes(); showVersion(); render(); })
  .catch(e => { $app.innerHTML = `<p>Failed to load data.json: ${esc(e)}</p><p class="muted">Generate it with extract.py and serve this folder over HTTP.</p>`; });
