// Live 3D viewer for the showcase pages. Every <section class="live"> shows the models of its data-set, from the host's own list,
// so new models appear without touching the page. A model loads only when someone opens it.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { HOST, LIST, HIDE, NO3D, load, dispose } from './load.js';
import { SKY, backdrop } from './sky.js';

const REST = /^(Idle|Core_Idle|EVA_Float|Blink)$/;                      // runs from the start
const LOOP = /^(Idle|Walk|Run|Console|Talk|Seated|EVA_Float|EVA_Walk|EVA_Work|Work|Rest|Docked|Blink|Mouth_Talk|Core_.*|.*Sweep)$/;
const FACE = /^(Blink|Mouth_|Voice_|Face_|Visor_|Grip_)/;                        // may run on top of a body movement
const PHONE = matchMedia('(pointer: coarse)').matches;
const SPACE = /^(Outside|Inside|Worlds|Damage and wreck|In space|Asteroids|Debris|Effects|Explosions|Nebulae|Ships|Rogue planet)$/;      // groups that have the stars behind them
const GROUND = /hospital ward/i;                                                 // rooms that stand on a planet
const mb = n => n < 1e6 ? '<1 MB' : Math.round(n / 1e6) + ' MB';
const words = s => s.replace(/_/g, ' ').replace(/\b0(\d)\b/g, '$1');

function start(box, list) {
  const stage = box.querySelector('.stage'), say = box.querySelector('.say'), name = box.querySelector('.title b'), clips = box.querySelector('.clips'), pick = box.querySelector('.pick');
  const renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.domElement.tabIndex = 0; renderer.domElement.className = 'own';
  renderer.domElement.setAttribute('aria-label', '3D view. Drag to turn, scroll to move closer.');
  stage.replaceChildren(renderer.domElement);
  renderer.domElement.addEventListener('webglcontextlost', () => { say.textContent = 'The browser stopped the 3D view. Reload the page to start it again.'; });
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(38, 1, .01, 100), black = new THREE.Color('#080b12'), controls = new OrbitControls(camera, renderer.domElement);
  scene.background = black;
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), .04).texture;
  const sun = new THREE.DirectionalLight('#fff4e6', 3), rim = new THREE.DirectionalLight(getComputedStyle(box).getPropertyValue('--light').trim() || '#9fb4c8', 1.6), lamp = new THREE.PointLight('#fff1dd', 0, 0, 1), torch = new THREE.SpotLight('#f4f7ff', 0, 0, .5, .7, 2);
  sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
  scene.add(sun, sun.target, rim, rim.target, lamp, torch, torch.target);
  const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4 })), bloom = new UnrealBloomPass(new THREE.Vector2(4, 4), .022, .2, 1);
  const pass = bloom.materialHighPassFilter;                                     // a glint of sunlight glows no more than a lamp does
  pass.fragmentShader = pass.fragmentShader.replace('mix( outputColor, texel, alpha )', 'mix( outputColor, min( texel, vec4( 2.5 ) ), alpha )');
  const solids = new RenderPass(scene, camera); composer.addPass(solids); composer.addPass(bloom); composer.addPass(new OutputPass());
  controls.enableDamping = true;
  const timer = new THREE.Timer(), keys = new Set();
  const middle = new THREE.Vector3();
  let model, mixer, looks, gas, sky, flying = false, inside = false, size = 1, body, rest, turn = 0, seen = true;

  function fit() {
    const w = stage.clientWidth, h = stage.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h); composer.setPixelRatio(renderer.getPixelRatio()); composer.setSize(w, h); sky?.fit(renderer.domElement.height);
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

  // where to stand and look in rooms whose best view is not simply the most open spot: eye, then target
  const START = { common_resolve_engine_room: [[4.6, 6.25, 10.6], [-1, 5, 0]] };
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

  // open ground, by lamplight: on the first place to stand, looking the way it points
  const open = () => list[now].kind === 'ground', fall = new THREE.Raycaster(), DOWN = new THREE.Vector3(0, -1, 0);
  function ground(p, from = p.y) {
    const hit = []; model.traverseVisible(o => { if (o.isMesh) hit.push(o); });
    fall.set(new THREE.Vector3(p.x, from, p.z), DOWN); return fall.intersectObjects(hit, false)[0]?.point.y;
  }
  function standOutside() {
    const spot = model.getObjectByName('Stand_01'), at = spot.getWorldPosition(new THREE.Vector3()), way = new THREE.Vector3(0, -.14, 1).normalize().applyQuaternion(spot.getWorldQuaternion(new THREE.Quaternion()));
    at.y = (ground(at, at.y + 2) ?? at.y) + 1.7; camera.position.copy(at); controls.target.copy(at).addScaledVector(way, .05);
  }

  function frame() {
    const b = bounds(model), c = b.getCenter(new THREE.Vector3()), r = b.getSize(new THREE.Vector3()).length() / 2;
    size = r; middle.copy(c);
    const deep = list[now].kind === 'world';
    camera.near = open() ? .1 : inside ? .03 : r / 200; camera.far = r * 40; camera.fov = inside ? 65 : 34;
    controls.rotateSpeed = inside ? -.4 : 1; controls.enableZoom = controls.enablePan = !inside;
    controls.minDistance = inside ? 0 : r * .08; controls.maxDistance = r * 8;
    bloom.strength = deep || who() ? .01 : .022;
    const start = START[Object.keys(START).find(k => JSON.stringify(list[now]).includes(k))];
    if (start) { camera.position.set(...start[0]); controls.target.copy(camera.position).addScaledVector(new THREE.Vector3(...start[1]).sub(camera.position).normalize(), .05); }
    else if (open()) standOutside();
    else if (inside) standInside(b);
    else {
      const k = list[now].kind, tall = b.max.y - b.min.y, d = who() ? tall * .56 / Math.tan(THREE.MathUtils.degToRad(17)) + r * .3 : r / Math.sin(THREE.MathUtils.degToRad(17)) * ({ effect: 1.1, city: .5, world: .72 }[k] ?? .66) * Math.max(1, 1.15 / camera.aspect);
      camera.position.copy(c).add((who() ? new THREE.Vector3(.35, .12, 1) : new THREE.Vector3(.75, .38, 1)).normalize().multiplyScalar(d));
      controls.target.copy(c);
    }
    sun.position.copy(c).add(new THREE.Vector3(.7, 1.1, .8).multiplyScalar(r * 2)); sun.target.position.copy(c);
    Object.assign(sun.shadow.camera, { left: -r, right: r, top: r, bottom: -r, near: r * .1, far: r * 6 }); sun.shadow.camera.updateProjectionMatrix();
    sun.shadow.normalBias = r * .003; sun.shadow.bias = -.0003;                  // in step with the model's size, or big things shadow themselves in stripes
    rim.position.copy(c).add(new THREE.Vector3(-1, .4, -1.2).multiplyScalar(r * 2)); rim.target.position.copy(c);
    sun.intensity = inside ? 0 : deep ? 4 : who() ? 1.5 : 2.6; rim.intensity = inside || deep || list[now].kind === 'city' ? 0 : who() ? .9 : 1.6; lamp.intensity = inside && !open() ? 3 : 0; torch.intensity = open() ? 260 : 0;
    scene.environmentIntensity = open() ? .02 : deep ? .015 : inside ? .55 : who() ? .5 : .45;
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

  // the stars and the galaxy behind what flies in space, seen from the home system of these people. They come after the model, and the view works without them
  const home = box.dataset.set === 'ships' ? '' : box.dataset.set;
  backdrop({ phone: PHONE }).then(s => { sky = s; sky.place(home); sky.fit(renderer.domElement.height); scene.add(sky.root); if (model) space(list[now]); }).catch(console.error);
  function space(m) {
    const on = !!sky && SPACE.test(m.group) && m.kind !== 'city' && !GROUND.test(m.name), deep = m.kind === 'nebula';
    scene.background = on ? null : black; bloom.enabled = !on && !deep;             // nothing glows around stars or gas
    if (!sky) return;
    sky.root.visible = on; sky.bright(.62, .7); sky.base.setRGB(...(deep ? [0, 0, 0] : [.0022, .003, .0055]));
    deep ? sky.slant(new THREE.Vector3(-.12, -.1, -1.32), .6, -.55, .1) : sky.slant(new THREE.Vector3(-.75, -.38, -1), .5);
  }

  // a nebula: no model, but a cloud to fly into, with a starship ahead of you
  const pushed = new THREE.Vector3(), step = new THREE.Vector3();
  let held = 0, drawn = 0;
  async function cloud(m, mine) {
    const tell = p => { if (mine === ticket) say.textContent = `Loading, ${Math.round(p * 100)}% of ${mb(m.size)}`; };
    if (!gas) { const made = await (await import('./nebula.js')).default({ renderer, scene, camera, phone: PHONE }); if (!gas) { gas = made; composer.insertPass(gas.pass, 1); fit(); } }
    const data = await gas.load(m, tell);
    if (mine !== ticket) return;
    clear(); inside = flying = true; space(m);
    const aim = gas.show(data);
    gas.pass.enabled = true; solids.enabled = false;
    model = new THREE.Group(); model.add(gas.lights); scene.add(model); clips.hidden = true;
    sun.intensity = rim.intensity = lamp.intensity = torch.intensity = 0; scene.environmentIntensity = .05;
    controls.rotateSpeed = -.4; controls.enableZoom = controls.enablePan = false; controls.minDistance = 0; controls.maxDistance = Infinity; turn = 0;
    controls.target.copy(aim).sub(camera.position).normalize().multiplyScalar(.05).add(camera.position); pushed.set(0, 0, 0); camera.updateProjectionMatrix(); controls.update();
    say.textContent = PHONE ? 'Drag to look around, pinch to fly.' : 'Drag to look around. Scroll or use the arrow keys to fly.';
    box.dataset.shown = m.file;
    const ship = await gas.escort().catch(console.error);                         // the cloud is worth seeing without it
    if (!ship) return;
    if (mine !== ticket) return dispose(ship.root);
    model.add(ship.root); gas.join(ship);
  }
  function soar(dt) {                                                            // the wheel gives a push that runs out, a key held down gets faster
    const k = n => keys.has(n) ? 1 : 0, go = k('ArrowUp') - k('ArrowDown'), side = k('ArrowRight') - k('ArrowLeft');
    held = go || side ? Math.min(held + dt, 2) : 0;
    const e = camera.matrixWorld.elements, v = 500 + 1100 * held, out = 1 - Math.exp(-5 * dt);
    step.copy(pushed).multiplyScalar(out); pushed.sub(step);
    step.x += (-e[8] * go + e[0] * side) * v * dt; step.y += (-e[9] * go + e[1] * side) * v * dt; step.z += (-e[10] * go + e[2] * side) * v * dt;
    const far = list[now].size_m * 1.7, to = camera.position.clone().add(step);
    if (to.length() > far && to.length() > camera.position.length()) { step.set(0, 0, 0); pushed.set(0, 0, 0); }
    camera.position.add(step); controls.target.add(step);
  }
  const push = m => pushed.addScaledVector(camera.getWorldDirection(new THREE.Vector3()), m);
  let apart = 0;
  const gap = e => Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
  renderer.domElement.addEventListener('touchstart', e => { if (e.touches.length === 2) apart = gap(e); }, { passive: true });
  renderer.domElement.addEventListener('touchmove', e => { if (flying && e.touches.length === 2) { const g = gap(e); push((g - apart) * 30); apart = g; } }, { passive: true });

  function clear() {                                                             // makes room for what comes next
    if (!model) return;
    gas?.lights.removeFromParent(); scene.remove(model); mixer?.stopAllAction(); dispose(model); model = mixer = null; flying = false;
    if (gas?.pass.enabled) { gas.pass.enabled = false; solids.enabled = true; controls.maxDistance = Infinity; }
  }

  let now = 0, ticket = 0;
  async function show(i) {
    now = i;
    const mine = ++ticket, m = list[i];
    pick.querySelectorAll('button').forEach((b, k) => b.setAttribute('aria-pressed', k === i));
    name.textContent = m.name; say.textContent = `Loading, ${mb(m.size)}`;
    try {
      if (m.kind === 'nebula') return await cloud(m, mine);
      const gltf = await load(m, p => { if (mine === ticket) say.textContent = `Loading, ${Math.round(p * 100)}% of ${mb(m.size)}`; });
      const people = m.people && await (await fetch(HOST + encodeURI(m.people))).json();
      if (mine !== ticket) return;
      clear();
      model = gltf.scene; inside = /room|ground/.test(m.kind); looks = people; space(m);
      model.traverse(o => {
        if (HIDE.test(o.name) || o.isLight || (m.kind === 'city' && /^LOD[1-9]/.test(o.name))) o.visible = false;
        if (o.isMesh && m.kind === 'world') world(o);
        if (o.isMesh && PHONE) slim(o.material);
        if (o.isMesh) { o.castShadow = o.receiveShadow = !inside && !/world|city|effect/.test(m.kind) && !/^Soot/.test(o.name); if (m.kind === 'city') [o.material].flat().forEach(t => { t.emissiveIntensity = 0; }); if (o.isSkinnedMesh) o.frustumCulled = false; }
      });
      scene.add(model); buttons(gltf); if (looks) dress(); mixer.update(0); frame(); turn = who() || inside || m.kind === 'effect' ? 0 : 1;
      say.textContent = inside ? PHONE ? 'Drag to look around.' : 'Drag to look around. Scroll or use the arrow keys to walk.' : PHONE ? 'Drag to turn, pinch to zoom.' : 'Drag to turn, scroll to zoom, right-drag to move.';
      box.dataset.shown = m.file;
    } catch (e) { console.error(e); if (mine === ticket) say.textContent = `${m.name} could not be loaded. Try again, or pick another.`; }
  }
  function walk(d) {
    const f = new THREE.Vector3().subVectors(controls.target, camera.position).setY(0).normalize().multiplyScalar(d);
    const b = bounds(model), p = camera.position.clone().add(f);
    if (!d || !b.containsPoint(p)) return;
    if (open()) { const y = ground(p); if (y === undefined || Math.abs(y + 1.7 - p.y) > Math.abs(d) * 1.2 + .05) return; f.y = y + 1.7 - p.y; }      // no stepping off a cliff
    camera.position.add(f); controls.target.add(f);
  }
  renderer.domElement.addEventListener('wheel', e => { if (flying) { e.preventDefault(); push(-THREE.MathUtils.clamp(e.deltaY * (e.deltaMode ? 33 : 1), -120, 120) * 8); } else if (inside) { e.preventDefault(); walk(-Math.sign(e.deltaY) * .3); } }, { passive: false });
  renderer.domElement.addEventListener('keydown', e => { if (/^Arrow/.test(e.key)) { e.preventDefault(); keys.add(e.key); } });
  addEventListener('keyup', e => keys.delete(e.key));
  controls.addEventListener('start', () => { turn = 0; });
  renderer.setAnimationLoop(() => {
    timer.update(); const dt = Math.min(timer.getDelta(), .1);
    if (!seen || !model || box.inert) return;
    mixer?.update(dt);
    if (flying) { gas.watch(performance.now() - drawn); drawn = performance.now(); soar(dt); }
    else if (inside) { walk(((keys.has('ArrowUp') ? 1 : 0) - (keys.has('ArrowDown') ? 1 : 0)) * dt * 2.2 || 0); lamp.position.copy(camera.position); torch.position.copy(camera.position); torch.target.position.copy(camera.position).add(camera.getWorldDirection(new THREE.Vector3())); }
    controls.autoRotate = !!turn; controls.autoRotateSpeed = .7;
    controls.update(); if (flying) gas.fly(step, dt);
    if (model && !inside) {                                                      // near and far hug the model, so close surfaces stay apart
      const d = camera.position.distanceTo(middle);
      camera.near = Math.max(d - size * 1.3, size * .004); camera.far = d + size * 1.6; camera.updateProjectionMatrix();
    }
    composer.render(dt);
  });
  box.querySelector('.full').onclick = () => document.fullscreenElement ? document.exitFullscreen() : box.requestFullscreen();
  fit(); box.classList.add('on');
  box.view = { camera, controls, scene, show, get model() { return model; }, get gas() { return gas; } };
  return show;
}

for (const box of document.querySelectorAll('.live')) {
  const say = box.querySelector('.say'), pick = box.querySelector('.pick'), open = box.querySelector('.open');
  const lost = text => { box.classList.add('lost'); open.hidden = true; say.textContent = text; };
  Promise.all([LIST, SKY.catch(() => ({ nebulae: [] }))]).then(([models, { nebulae }]) => {
    const all = [...nebulae, ...models];
    const list = box.dataset.set === 'ships' ? all.filter(m => m.name === 'Ship').map(m => ({ ...m, name: words(m.file.split('/')[1].slice(0, -4)).replace(/\b(?!of\b)\w/g, c => c.toUpperCase()), group: 'Ships' })) : all.filter(m => m.set === box.dataset.set);
    if (box.dataset.first) list.sort((a, b) => (b.file.endsWith(box.dataset.first)) - (a.file.endsWith(box.dataset.first)));
    let show, group, row;
    const go = k => {
      try { show ??= start(box, list); } catch (e) { console.error(e); lost(`${NO3D} The pictures work without it.`); return; }
      show(k);
    };
    list.forEach((m, k) => {
      if (m.group !== group) { group = m.group; row = document.createElement('div'); const b = document.createElement('b'); b.textContent = group; row.append(b); pick.append(row); }
      const b = document.createElement('button'); b.type = 'button'; b.textContent = m.name; b.title = mb(m.size); b.onclick = () => go(k); row.append(b);
    });
    box.addEventListener('see', e => { const k = list.findIndex(m => new RegExp(e.detail, 'i').test(m.file)); if (k >= 0) go(k); });
    open.disabled = false; open.onclick = () => go(0); say.textContent = `${list.length} models`;
  }).catch(e => { console.error(e); lost('The 3D models are out of reach right now. Try again later.'); });
}
