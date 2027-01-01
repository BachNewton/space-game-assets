// The host's list of models, and a loader for them. Large models come in pieces.
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
export const HOST = document.querySelector('meta[name=models]').content;
export const LIST = fetch(HOST + 'models.json').then(r => { if (!r.ok) throw Error(r.status); return r.json(); });
export const NO3D = 'This browser could not start 3D graphics. Turn on hardware acceleration in its settings (in Firefox: Settings, General, Performance), restart it and try again. Updating the graphics driver or using another browser can also help.';
export const HIDE = /^(Collision|Trigger)(_|$)|_Light_Unsafe/;                   // helper shapes for the game, not for the eye

export async function bytes(files, size, tell = () => {}) {                       // several files in a row, as one
  const out = new Uint8Array(size);
  let at = 0;
  for (const f of files) {
    const r = await fetch(HOST + encodeURI(f));
    if (!r.ok) throw Error(`${f}: ${r.status}`);
    for (const rd = r.body.getReader(); ;) { const { done, value } = await rd.read(); if (done) break; out.set(value, at); at += value.length; tell(at / size); }
  }
  if (at !== size) throw Error(`${files[0]}: ${at} of ${size} bytes`);
  return out;
}
export async function load(m, tell) {
  const data = await bytes(m.pieces ? Array.from({ length: m.pieces }, (_, i) => `${m.file}.${i}`) : [m.file], m.size, tell);
  return new GLTFLoader().parseAsync(data.buffer, '');
}

export function dispose(root) {
  root.traverse(o => { if (o.isMesh) { o.geometry.dispose(); [o.material].flat().forEach(t => { for (const v of Object.values(t)) v?.isTexture && v.dispose(); t.dispose(); }); } });
}
