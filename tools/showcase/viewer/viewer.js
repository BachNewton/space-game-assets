// Live 3D viewer for the showcase pages. Every <section class="live"> shows the models of its data-set, from the host's own list,
// so new models appear without touching the page. A model loads only when someone opens it.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

const HIDE = /^(Collision|Trigger)(_|$)|_Light_Unsafe/;                          // helper shapes for the game, not for the eye
const REST = /^(Idle|Core_Idle|YardIdle|EVA_Float|Blink)$/;                      // runs from the start
const LOOP = /^(Idle|Idle_Original|Walk|Run|Console|Talk|Seated|EVA_Float|EVA_Walk|EVA_Work|Work|Move|Rest|Docked|Blink|Mouth_Talk|Voice_Talk|Core_.*|YardIdle|.*Sweep)$/;
const FACE = /^(Blink|Mouth_|Voice_|Face_|Visor_|Grip_)/;                        // may run on top of a body movement
const HOST = document.querySelector('meta[name=models]').content;
const LIST = fetch(HOST + 'models.json').then(r => { if (!r.ok) throw Error(r.status); return r.json(); });
const PHONE = matchMedia('(pointer: coarse)').matches;
const DEEP = new Set(['world', 'nebula']);                                       // lit by one sun, or by nothing
const mb = n => n < 1e6 ? '<1 MB' : Math.round(n / 1e6) + ' MB';
const words = s => s.replace(/_/g, ' ').replace(/\b0(\d)\b/g, '$1');

async function load(m, tell) {                                                    // large models come in pieces
  const files = m.pieces ? Array.from({ length: m.pieces }, (_, i) => `${m.file}.${i}`) : [m.file], out = new Uint8Array(m.size);
  let at = 0;
  for (const f of files) {
    const r = await fetch(HOST + encodeURI(f));
    if (!r.ok) throw Error(`${f}: ${r.status}`);
    for (const rd = r.body.getReader(); ;) { const { done, value } = await rd.read(); if (done) break; out.set(value, at); at += value.length; tell(at / m.size); }
  }
  if (at !== m.size) throw Error(`${m.file}: ${at} of ${m.size} bytes`);
  return new GLTFLoader().parseAsync(out.buffer, '');
}

function start(box, list) {
  const stage = box.querySelector('.stage'), say = box.querySelector('.say'), clips = box.querySelector('.clips'), pick = box.querySelector('.pick');
  const renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.domElement.tabIndex = 0;
  renderer.domElement.setAttribute('aria-label', '3D view. Drag to turn, scroll to move closer.');
  stage.replaceChildren(renderer.domElement);
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(38, 1, .01, 100), controls = new OrbitControls(camera, renderer.domElement);
  scene.background = new THREE.Color('#080b12');
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), .04).texture;
  const sun = new THREE.DirectionalLight('#fff4e6', 3), rim = new THREE.DirectionalLight(getComputedStyle(box).getPropertyValue('--light').trim() || '#9fb4c8', 1.6), lamp = new THREE.PointLight('#fff1dd', 0, 0, 1);
  sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
  scene.add(sun, sun.target, rim, rim.target, lamp);
  const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4 })), bloom = new UnrealBloomPass(new THREE.Vector2(4, 4), .022, .2, 1);
  const pass = bloom.materialHighPassFilter;                                     // a glint of sunlight glows no more than a lamp does
  pass.fragmentShader = pass.fragmentShader.replace('mix( outputColor, texel, alpha )', 'mix( outputColor, min( texel, vec4( 2.5 ) ), alpha )');
  composer.addPass(new RenderPass(scene, camera)); composer.addPass(bloom); composer.addPass(new OutputPass());
  controls.enableDamping = true;
  const timer = new THREE.Timer(), keys = new Set();
  let model, mixer, looks, cards = [], inside = false, size = 1, body, rest, turn = 0, seen = true;

  function fit() {
    const w = stage.clientWidth, h = stage.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h); composer.setPixelRatio(renderer.getPixelRatio()); composer.setSize(w, h);
    camera.aspect = w / h; camera.updateProjectionMatrix();
  }
  new ResizeObserver(fit).observe(stage);
  new IntersectionObserver(e => { seen = e[0].isIntersecting; }).observe(stage);

  function bounds(root) {
    const b = new THREE.Box3();
    root.updateMatrixWorld(true);                                                // skinned parts only take on the person's height here
    root.traverseVisible(o => { if (o.isMesh) { if (o.isSkinnedMesh) { o.computeBoundingBox(); b.union(o.boundingBox.clone().applyMatrix4(o.matrixWorld)); } else b.expandByObject(o); } });
    return b;
  }

  function standInside(b) {                                                      // the most open spot at eye height, looking across the room
    const c = b.getCenter(new THREE.Vector3()), s = b.getSize(new THREE.Vector3()), ray = new THREE.Raycaster(), solid = [];
    model.traverseVisible(o => { if (o.isMesh) solid.push(o); });
    let best = -1, at = c.clone(), look = new THREE.Vector3(0, 0, 1);
    for (let i = 1; i < 6; i++) for (let k = 1; k < 6; k++) {
      const p = new THREE.Vector3(b.min.x + s.x * i / 6, 0, b.min.z + s.z * k / 6);
      ray.set(new THREE.Vector3(p.x, c.y, p.z), new THREE.Vector3(0, -1, 0));
      const floor = ray.intersectObjects(solid, false)[0];
      if (!floor) continue;
      p.y = floor.point.y + 1.65;
      if (p.y > b.max.y - .2) continue;
      let sum = 0, near = 99, far = 0, way;
      for (let a = 0; a < 12; a++) {
        const d = new THREE.Vector3(Math.sin(a * Math.PI / 6), -.08, Math.cos(a * Math.PI / 6)).normalize();
        ray.set(p, d);
        const h = ray.intersectObjects(solid, false)[0], l = h ? h.distance : 0;         // open space counts as outside
        sum += Math.min(l, 8); near = Math.min(near, l);
        if (l > far) { far = l; way = d; }
      }
      const score = sum / 12 + Math.min(near, 1.2) * 3;
      if (score > best && way) { best = score; at = p; look = way; }
    }
    camera.position.copy(at); controls.target.copy(at).addScaledVector(look, .05);
  }

  function frame() {
    const b = bounds(model), c = b.getCenter(new THREE.Vector3()), r = b.getSize(new THREE.Vector3()).length() / 2;
    size = r;
    const deep = DEEP.has(list[now].kind);
    camera.near = inside ? .03 : r / 200; camera.far = r * 40; camera.fov = inside ? 65 : 34;
    controls.rotateSpeed = inside ? -.4 : 1; controls.enableZoom = controls.enablePan = !inside;
    controls.minDistance = inside ? 0 : r * .08; controls.maxDistance = r * 8;
    bloom.strength = deep || who() ? .01 : .022;
    if (inside) standInside(b);
    else {
      const k = list[now].kind, tall = b.max.y - b.min.y, d = who() ? tall * .56 / Math.tan(THREE.MathUtils.degToRad(17)) + r * .3 : r / Math.sin(THREE.MathUtils.degToRad(17)) * ({ effect: 1.1, city: .5, world: .72, nebula: .8 }[k] ?? .66) * Math.max(1, 1.15 / camera.aspect);
      camera.position.copy(c).add((who() ? new THREE.Vector3(.35, .12, 1) : new THREE.Vector3(.75, .38, 1)).normalize().multiplyScalar(d));
      controls.target.copy(c);
    }
    sun.position.copy(c).add(new THREE.Vector3(.7, 1.1, .8).multiplyScalar(r * 2)); sun.target.position.copy(c);
    Object.assign(sun.shadow.camera, { left: -r, right: r, top: r, bottom: -r, near: r * .1, far: r * 6 }); sun.shadow.camera.updateProjectionMatrix();
    sun.shadow.normalBias = r * .003; sun.shadow.bias = -.0003;                  // in step with the model's size, or big things shadow themselves in stripes
    rim.position.copy(c).add(new THREE.Vector3(-1, .4, -1.2).multiplyScalar(r * 2)); rim.target.position.copy(c);
    sun.intensity = inside ? 0 : deep ? 4 : who() ? 1.5 : 2.6; rim.intensity = inside || deep || list[now].kind === 'city' ? 0 : who() ? .9 : 1.6; lamp.intensity = inside ? 3 : 0;
    scene.environmentIntensity = deep ? .015 : inside ? .55 : who() ? .5 : .45;
    camera.updateProjectionMatrix(); controls.update();
  }

  function buttons(gltf) {
    clips.replaceChildren(); body = rest = null;
    if (looks) { const b = document.createElement('button'); b.type = 'button'; b.className = 'next'; b.textContent = 'Another person'; b.onclick = dress; clips.append(b); }
    mixer = new THREE.AnimationMixer(model);
    const all = [...gltf.animations].sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
    const idle = all.find(a => a.name === 'Idle') || all.find(a => a.name === 'EVA_Float');
    const blast = list[now].kind === 'effect', body1 = who();
    for (const a of all) {
      const act = mixer.clipAction(a), face = FACE.test(a.name), loop = blast || LOOP.test(a.name), base = a === idle, auto = blast || base || (REST.test(a.name) && !/^(Idle|EVA_Float)$/.test(a.name));
      if (!loop) { act.setLoop(THREE.LoopOnce); act.clampWhenFinished = true; }
      const go = document.createElement('button');
      go.type = 'button'; go.textContent = words(a.name);
      const on = v => go.setAttribute('aria-pressed', v);
      on(auto);
      if (auto) act.play();
      if (base) { rest = { act, on }; body = rest; }
      go.onclick = () => {
        const was = go.getAttribute('aria-pressed') === 'true';
        if (body1 && !face) {                                                   // one body movement at a time, blended
          if (body && body.act !== act) { body.act.fadeOut(.3); body.on(false); }
          act.reset().setEffectiveWeight(1).fadeIn(.3).play(); on(true); body = { act, on };
        } else if (loop) { was ? act.stop() : act.reset().play(); on(!was); }
        else { act.paused = false; act.enabled = true; act.timeScale = was ? -1 : 1; if (!was) act.time = Math.max(act.time, 0) % a.duration; act.play(); on(!was); }   // doors and gear: open, then close
      };
      clips.append(go);
    }
    mixer.addEventListener('finished', e => {                                    // people go back to standing
      if (body1 && rest && body && e.action === body.act && body !== rest) {
        const b = body; setTimeout(() => { if (body === b) { b.act.fadeOut(.5); b.on(false); rest.act.reset().fadeIn(.5).play(); rest.on(true); body = rest; } }, 1400);
      }
    });
    clips.hidden = !all.length;
  }

  const who = () => /person|kit/.test(list[now].kind);

  function world(o) {                                                            // clouds, then air, then rings; city lights only on the night side
    o.renderOrder = [/Cloud/i, /Atmos/i, /Ring/i].findIndex(n => n.test(o.name)) + 1;
    if (!/NightLights/i.test(o.name + o.parent?.name)) return;
    o.material.onBeforeCompile = s => {
      s.uniforms.toSun = { value: sun.position };
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vOut;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvOut = mat3(modelMatrix) * normal;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vOut; uniform vec3 toSun;').replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\nfloat night = smoothstep(.12, -.12, dot(normalize(vOut), normalize(toSun))); totalEmissiveRadiance *= night; diffuseColor.a *= night;');
    };
  }
  function slim(m) {                                                             // phones run out of memory on 8K pictures
    for (const t of Object.values(m)) if (t?.isTexture && t.image?.width > 4096) {
      const c = document.createElement('canvas'); c.width = 4096; c.height = Math.round(t.image.height * 4096 / t.image.width);
      c.getContext('2d').drawImage(t.image, 0, 0, c.width, c.height); t.image = c; t.needsUpdate = true;
    }
  }
  const plain = s => s.replace(/[\s.]/g, m => m === '.' ? '' : '_');              // the loader's way of writing node names
  function dress() {                                                             // one of the kit's ready-rolled people
    const p = looks[Math.floor(Math.random() * looks.length)], m = list[now], show = new Set(p.show.map(plain)), dir = m.file.replace(/[^/]*$/, '');
    const art = new THREE.TextureLoader().load(HOST + encodeURI(dir + p.head)); art.flipY = false; art.colorSpace = THREE.SRGBColorSpace;
    model.traverse(o => {
      if (!o.isMesh) return;
      const part = /^(Body|Face|Hair|Extra|Gear|Rank)_/.test(o.parent.name) ? o.parent : o;   // a part in several materials is a group
      o.visible = show.has(part.name); if (part !== o) part.visible = o.visible;
      if (!o.visible) return;
      o.material = (o.userData.first ??= o.material).clone();
      const name = o.material.name.replace(/\.\d+$/, ''), dye = p.dyes[o.material.name] ?? p.dyes[name];
      if (/^(Face|Hair|Extra)_/.test(part.name)) { if (o.material.map) { o.material.map = art; } }
      else if (name === 'Skin') o.material.color.setRGB(...p.skin);
      if (dye) o.material.color.setRGB(...dye);
      for (const [k, v] of Object.entries(p.shape)) if (o.morphTargetDictionary?.[k] !== undefined) o.morphTargetInfluences[o.morphTargetDictionary[k]] = v;
    });
    model.scale.setScalar(p.height);
    box.dataset.look = p.show.join(' ');
  }

  let now = 0, ticket = 0;
  async function show(i) {
    now = i;
    const mine = ++ticket, m = list[i];
    pick.querySelectorAll('button').forEach((b, k) => b.setAttribute('aria-pressed', k === i));
    say.textContent = `Loading ${m.name}, ${mb(m.size)}`;
    try {
      const gltf = await load(m, p => { if (mine === ticket) say.textContent = `Loading ${m.name}, ${Math.round(p * 100)}% of ${mb(m.size)}`; });
      const people = m.people && await (await fetch(HOST + encodeURI(m.people))).json();
      if (mine !== ticket) return;
      if (model) { scene.remove(model); mixer.stopAllAction(); model.traverse(o => { if (o.isMesh) { o.geometry.dispose(); [o.material].flat().forEach(t => { for (const v of Object.values(t)) v?.isTexture && v.dispose(); t.dispose(); }); } }); }
      model = gltf.scene; inside = m.kind === 'room'; looks = people; cards = [];
      model.traverse(o => {
        if (HIDE.test(o.name) || (m.kind === 'city' && /^LOD[1-9]/.test(o.name))) o.visible = false;
        if (m.kind === 'nebula' && /^Card/.test(o.name)) cards.push(o);
        if (o.isMesh && m.kind === 'world') world(o);
        if (o.isMesh && PHONE) slim(o.material);
        if (o.isMesh) { o.castShadow = o.receiveShadow = !inside && !/world|nebula|city|effect/.test(m.kind) && !/^Soot/.test(o.name); if (m.kind === 'city') [o.material].flat().forEach(t => { t.emissiveIntensity = 0; }); if (o.isSkinnedMesh) o.frustumCulled = false; }
      });
      scene.add(model); buttons(gltf); if (looks) dress(); mixer.update(0); frame(); turn = who() || inside || m.kind === 'effect' ? 0 : 1;
      say.textContent = inside ? 'Drag to look around. Scroll or use the arrow keys to walk.' : 'Drag to turn, scroll to zoom, right-drag to move.';
      box.dataset.shown = m.file;
    } catch (e) { console.error(e); if (mine === ticket) say.textContent = `${m.name} could not be loaded. Try again, or pick another.`; }
  }
  function walk(d) {
    const f = new THREE.Vector3().subVectors(controls.target, camera.position).setY(0).normalize().multiplyScalar(d);
    const b = bounds(model), p = camera.position.clone().add(f);
    if (b.containsPoint(p)) { camera.position.add(f); controls.target.add(f); }
  }
  renderer.domElement.addEventListener('wheel', e => { if (inside) { e.preventDefault(); walk(-Math.sign(e.deltaY) * .3); } }, { passive: false });
  renderer.domElement.addEventListener('keydown', e => { if (/^Arrow/.test(e.key)) { e.preventDefault(); keys.add(e.key); } });
  addEventListener('keyup', e => keys.delete(e.key));
  controls.addEventListener('start', () => { turn = 0; });
  renderer.setAnimationLoop(() => {
    timer.update(); const dt = Math.min(timer.getDelta(), .1);
    if (!seen || !model) return;
    mixer.update(dt);
    if (inside) { walk(((keys.has('ArrowUp') ? 1 : 0) - (keys.has('ArrowDown') ? 1 : 0)) * dt * 2.2 || 0); lamp.position.copy(camera.position); }
    controls.autoRotate = !!turn; controls.autoRotateSpeed = .7;
    controls.update(); for (const c of cards) c.quaternion.copy(camera.quaternion);
    composer.render(dt);
  });
  box.querySelector('.full').onclick = () => document.fullscreenElement ? document.exitFullscreen() : box.requestFullscreen();
  fit(); box.classList.add('on');
  box.view = { camera, controls, scene, show, get model() { return model; } };
  return show;
}

for (const box of document.querySelectorAll('.live')) {
  const say = box.querySelector('.say'), pick = box.querySelector('.pick'), open = box.querySelector('.open');
  LIST.then(all => {
    const list = box.dataset.set === 'ships' ? all.filter(m => m.name === 'Ship').map(m => ({ ...m, name: words(m.file.split('/')[1].slice(0, -4)).replace(/\b(?!of\b)\w/g, c => c.toUpperCase()), group: 'Ships' })) : all.filter(m => m.set === box.dataset.set);
    if (box.dataset.first) list.sort((a, b) => (b.file.endsWith(box.dataset.first)) - (a.file.endsWith(box.dataset.first)));
    let show, group, row;
    const go = k => { show ??= start(box, list); show(k); };
    list.forEach((m, k) => {
      if (m.group !== group) { group = m.group; row = document.createElement('div'); const b = document.createElement('b'); b.textContent = group; row.append(b); pick.append(row); }
      const b = document.createElement('button'); b.type = 'button'; b.textContent = m.name; b.title = mb(m.size); b.onclick = () => go(k); row.append(b);
    });
    open.disabled = false; open.onclick = () => go(0); say.textContent = `${list.length} models`;
  }).catch(e => { console.error(e); open.hidden = true; say.textContent = 'The 3D models are out of reach right now. Try again later.'; });
}
for (const v of document.querySelectorAll('video.loop')) {                       // loops play while they are on screen
  new IntersectionObserver(e => { e[0].isIntersecting ? v.play().catch(() => {}) : v.pause(); }, { threshold: .25 }).observe(v);
}
