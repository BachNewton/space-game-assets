// The page of effects: plays one at a time with the engine of tools/effect_view, in its lighter versions. The list comes from the page itself.
import * as THREE from 'three';
import { HOST, LIST, NO3D, load } from './load.js';
import { SKY } from './sky.js';

const box = document.querySelector('.live'), stage = box.querySelector('.stage'), name = box.querySelector('.title b'), say = box.querySelector('.say'), open = box.querySelector('.open'), still = stage.querySelector('img');
const [kinds, who] = box.querySelectorAll('.clips'), pick = box.querySelector('.pick'), PAGE = JSON.parse(document.querySelector('#effects').textContent), ALL = PAGE.groups.flatMap(g => g.effects);
const PHONE = matchMedia('(pointer: coarse)').matches, REST = .8, mb = n => n < 1e6 ? 'less than 1 MB' : Math.round(n / 1e6) + ' MB';
// how finely it is drawn, from a good laptop down: the most pixels per point, the share of the gas's picture, and how many frames one shadow lasts. A slow computer moves down the list by itself
const LEVELS = [{ d: 1.5, share: .5, shadows: 1 }, { d: 1, share: .5, shadows: 2 }, { d: 1, share: .34, shadows: 4 }, { d: .75, share: .34, shadows: 6 }, { d: .55, share: .34, shadows: 12 }];
let fx, now = null, turn = 0, t = 0, wait = 0, last = 0, level = PHONE ? 1 : 0, slow = [], frames = 0, fresh = true, seen = true;
const at = { effect: ALL[0].id, kind: '', culture: '' };

const button = (text, on, go) => { const b = Object.assign(document.createElement('button'), { type: 'button', textContent: text }); b.setAttribute('aria-pressed', on); b.onclick = go; return b; };
function choices() {                                                             // the buttons, which choose the still image too where there is no 3D
  const e = ALL.find(x => x.id === at.effect), row = (el, list, k) => { el.hidden = list.length < 2 || !fx; el.replaceChildren(...list.map(([id, text]) => button(text, id === at[k], () => go({ [k]: id })))); };
  row(kinds, e.kinds, 'kind'); row(who, e.cultures, 'culture'); name.textContent = e.name; say.textContent = e.text;
  pick.replaceChildren(...PAGE.groups.map(g => { const d = document.createElement('div'), b = document.createElement('b'); b.textContent = g.name; d.append(b, ...g.effects.map(x => button(x.name, x.id === at.effect, () => go({ effect: x.id })))); return d; }));
  const on = pick.querySelector('[aria-pressed=true]'), r = on.getBoundingClientRect(), p = pick.getBoundingClientRect(); if (r.left < p.left || r.right > p.right - 40) pick.scrollLeft += r.left - p.left - p.width / 3;
  return e;
}
function picture(e) { still.src = `Pictures/${encodeURIComponent(e.still)}`; still.alt = e.name; delete still.dataset.src; still.style.opacity = 1; }

async function go(o) {
  const was = at.effect; Object.assign(at, o);
  const e = ALL.find(x => x.id === at.effect); if (!e.kinds.some(k => k[0] === at.kind)) at.kind = e.kinds[0][0]; if (e.cultures.length && !e.cultures.some(c => c[0] === at.culture)) at.culture = e.cultures[0][0];
  choices(); if (!now || was !== at.effect) picture(e); if (!fx) return;
  const mine = ++turn; now = null; say.textContent = 'Loading';
  try {
    const got = await fx.go({ effect: at.effect, kind: at.kind, culture: at.culture || 'human', view: e.view }); if (mine !== turn) return;
    level = Math.max(level - 1, PHONE ? 1 : 0); fit(); now = got; t = 0; wait = 0; slow = []; fresh = true; say.textContent = e.text; reach();
  } catch (x) { console.error(x); if (mine === turn) { picture(e); say.textContent = 'This effect could not be loaded. Choose another, or try again later.'; } }
}
function reach() { const d = fx.camera.position.distanceTo(fx.orbit.target); Object.assign(fx.orbit, { minDistance: d * .35, maxDistance: d * 2.2 }); }       // near enough to see grains, never lost in space
function fit() { const w = stage.clientWidth, h = stage.clientHeight, l = LEVELS[level]; if (!w || !h) return; fx.fit({ w, h, d: Math.min(devicePixelRatio, l.d), share: l.share, lift: Math.min(box.querySelector('.desk').offsetHeight / h * .35, .12) }); }

function draw(ms) {
  const gap = ms - last; last = ms; if (!now || !seen || box.inert || document.hidden) { slow = []; return; }
  const dt = Math.min(gap / 1000, .1); if (t < now.seconds || now.loop) t += dt; else if ((wait += dt) > REST) t = wait = 0;
  if (now.loop && t > now.seconds) t %= now.seconds;
  fx.orbit.update(); fx.hold(); const s = fx.renderer.shadowMap; s.autoUpdate = false; s.needsUpdate = fresh || frames++ % LEVELS[level].shadows === 0;
  fx.frame(Math.min(t, now.seconds)); if (fresh) { fresh = false; still.style.opacity = 0; return; }
  if (gap < 500) slow.push(gap); const sum = slow.reduce((a, b) => a + b, 0);                    // the first frames after a change say nothing
  if (slow.length > 50 || (slow.length > 9 && sum > 1200)) { const mid = slow.slice(4).sort((a, b) => a - b)[slow.length - 4 >> 1]; slow = []; if (mid > 30 && level < LEVELS.length - 1) { level = Math.min(level + (mid > 60 ? 2 : 1), LEVELS.length - 1); fit(); } }
}

async function noise() {                                                         // shared/nebulae/volumes/detail, which the host has as flat tiles, as a block that repeats
  const sky = await SKY, n = 128, pic = await createImageBitmap(await get(HOST + sky.detail.file).then(r => r.blob()), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' }), c = Object.assign(document.createElement('canvas'), { width: pic.width, height: pic.height }), x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(pic, 0, 0);
  const from = x.getImageData(0, 0, pic.width, pic.height).data, out = new Uint8Array(n * n * n * 2); for (let i = 0, z = 0; z < n; z++) for (let y = 0; y < n; y++) { let k = ((Math.floor(z / 16) * n + y) * pic.width + z % 16 * n) * 4; for (let q = 0; q < n; q++, k += 4) { out[i++] = from[k]; out[i++] = from[k + 1]; } }
  const b = new THREE.Data3DTexture(out, n, n, n); return Object.assign(b, { format: THREE.RGFormat, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, wrapR: THREE.RepeatWrapping, generateMipmaps: true, unpackAlignment: 1, needsUpdate: true });
}
const get = u => fetch(u).then(r => { if (!r.ok) throw Error(`${u}: ${r.status}`); return r; });
async function start() {
  const canvas = document.createElement('canvas'); if (!canvas.getContext('webgl2', { antialias: false, powerPreference: 'high-performance' })) throw Error('no WebGL 2');
  canvas.addEventListener('webglcontextlost', () => { say.textContent = 'The browser stopped the 3D view. Reload the page to start it again.'; now = null; });
  const [{ default: effects }, { default: data }, sky, detail, list] = await Promise.all([import('./effect/engine.js'), import('./effect/data.js'), SKY, noise(), LIST]);
  const stars = new Uint8Array(await get(HOST + sky.stars).then(r => r.arrayBuffer())), band = await new THREE.TextureLoader().loadAsync(HOST + sky.bands[4096]), by = new Map(list.map(m => [m.file, m])), left = new Map(list.flatMap(m => (m.lighter ?? []).map(l => [m.file.replace(/[^/]+$/, l), m])));
  Object.assign(band, { colorSpace: THREE.SRGBColorSpace, wrapS: THREE.RepeatWrapping, generateMipmaps: false, minFilter: THREE.LinearFilter });
  stage.prepend(canvas);
  fx = await effects(canvas, { ...data, noise: detail, file: f => '../viewer/effect/' + f.split('/').pop(), sky: { ...sky, stars, band, band_gain: .32, home: sky.systems['common-resolve'] }, model(f) { const m = by.get(f) ?? left.get(f); if (!m) throw Error(`${f} is not on the host`); return load(m, k => { if (!now) say.textContent = k < 1 ? `Loading ${Math.round(k * 100)}% of ${mb(m.size)}` : 'Getting it ready'; }); } },
    { lighter: true, alone: true, stage: PAGE.rooms, transporterRoom: PAGE.transporterRoom, shadows: PHONE ? 1024 : 2048, lampShadows: false, samples: PHONE ? 2 : 4 });
  new ResizeObserver(fit).observe(stage); new IntersectionObserver(e => { seen = e[0].isIntersecting; }).observe(stage); fit();
  addEventListener('visibilitychange', () => fx.renderer.setAnimationLoop(document.hidden ? null : draw)); fx.renderer.setAnimationLoop(draw);
  box.querySelector('.full').onclick = () => document.fullscreenElement ? document.exitFullscreen() : box.requestFullscreen(); window.effectsPage = { fx, get level() { return LEVELS[level]; }, get ready() { return !!now && !fresh; }, go };
}

box.classList.add('on'); still.dataset.src = `Pictures/${encodeURIComponent(choices().still)}`;
let begun; const begin = () => begun ??= (async () => {
  open.hidden = true; say.textContent = 'Getting ready';
  try { await start(); } catch (e) { console.error(e); box.classList.add('lost'); say.textContent = /WebGL/i.test(e.message) ? `${NO3D} The pictures work without it.` : 'The effects are out of reach right now. Try again later. The pictures work without them.'; begun = null; return; }
  await go({});
})();
open.disabled = false; open.onclick = begin;
box.addEventListener('see', e => { const b = document.querySelector(`#${e.detail} .strip [aria-pressed=true]`), file = b && decodeURIComponent(b.dataset.href.split('/').pop()), x = ALL.find(x => x.still === file); if (x) { const same = at.effect; Object.assign(at, { effect: x.id }); if (begun && x.id !== same) go({}); else { choices(); picture(x); } } begin(); });
