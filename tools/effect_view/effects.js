// This folder's page: serve the repo's root (python -m http.server 8123 --bind 127.0.0.1) and open /tools/effect_view/. Drag to turn, scroll to come closer.
// In the address: effect, culture, kind, view, far (lighter versions), stage (two rooms from stages.js: without and with a person), bare (for shoot.py).
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import effects from './engine.js';

const R = '../../', F = R + 'effects/', ask = new URLSearchParams(location.search), say = document.querySelector('#say'), form = document.forms[0], canvas = document.querySelector('canvas');
if (ask.has('bare')) document.body.classList.add('bare');
const get = u => fetch(u).then(r => { if (!r.ok) throw Error(u); return r; }), json = u => get(u).then(r => r.json()), text = u => get(u).then(r => r.text()), bytes = u => get(u).then(r => r.arrayBuffer()).then(b => new Uint8Array(b)), all = async (l, f) => Object.fromEntries(await Promise.all(l.map(async n => [n, await f(n)])));
const { shaders, data } = await json('names.json'), loader = new GLTFLoader();
const [G, D, catalog, map, stars, raw, band] = await Promise.all([all(shaders, n => text(F + `shaders/${n}.glsl`)), all(data, n => json(F + n + '.json')), json(R + 'catalog/catalog.json'), json(R + 'shared/sky/stars.json'), bytes(R + 'shared/sky/stars.bin'), bytes(R + 'shared/nebulae/volumes/detail.raw'), new THREE.TextureLoader().loadAsync(R + 'shared/sky/galaxy_band.png')]);
const noise = new THREE.Data3DTexture(raw, 128, 128, 128); Object.assign(noise, { format: THREE.RGFormat, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, wrapR: THREE.RepeatWrapping, generateMipmaps: true, unpackAlignment: 1, needsUpdate: true });
Object.assign(band, { colorSpace: THREE.SRGBColorSpace, wrapS: THREE.RepeatWrapping, generateMipmaps: false, minFilter: THREE.LinearFilter });
const src = { shaders: G, data: D, cat: catalog.entries, noise, file: f => R + f, model: f => loader.loadAsync(R + f), sky: { ...map, stars, band, home: map.systems.find(s => s.name === 'Meridian') ?? map.systems[0] } };
const room = ask.get('stage')?.split(','), fx = window.fx = await effects(canvas, src, { lighter: ask.has('far'), tell: on => say.textContent = on ? 'Loading' : '', ...(room && { stage: [room[0], room[1] ?? room[0]], transporterRoom: false }) }), { state } = fx;
const fit = () => fx.fit({ w: innerWidth, h: innerHeight, d: devicePixelRatio }); addEventListener('resize', fit); fit();
const go = async o => { await fx.go(o); const fill = (k, l) => { form[k].replaceChildren(...l.map(x => new Option(x))); form[k].value = state[k]; }; fill('effect', Object.keys(fx.KINDS)); fill('culture', fx.people); fill('kind', fx.KINDS[state.effect]); fill('view', fx.now.views); };
for (const k of ['effect', 'culture', 'kind', 'view']) form[k].onchange = () => go({ [k]: form[k].value });
let t = 0, last = performance.now(), run = true; form.play.onclick = () => { run = !run; form.play.textContent = run ? 'Pause' : 'Play'; }; form.time.oninput = () => { run = false; form.play.textContent = 'Play'; t = form.time.value * fx.now.seconds; };
await go(Object.fromEntries(['effect', 'culture', 'kind', 'view'].filter(k => ask.has(k)).map(k => [k, ask.get(k)])));
if (!ask.has('bare')) fx.renderer.setAnimationLoop(n => { const d = Math.min((n - last) / 1000, .1); last = n; if (!fx.now) return; if (run) { t = (t + d) % fx.now.seconds; form.time.value = t / fx.now.seconds; } fx.orbit.update(); fx.frame(t); });
document.body.dataset.ready = 1;
