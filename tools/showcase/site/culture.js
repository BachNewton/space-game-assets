// A page of full-screen views, one at a time. A scene shows one film or picture at full size and keeps the rest in the strip below it.
import { spread, steer } from './steer.js';
const views = [...document.querySelectorAll('.view')], tabs = [...document.querySelectorAll('.tabs a')], back = document.querySelector('.helm .back'), on = document.querySelector('.helm .on');
let now = -1;

const play = (v, yes) => v.querySelectorAll('video').forEach(f => yes ? f.play().catch(() => {}) : f.pause());
const wake = v => v?.querySelectorAll('img[data-src]').forEach(i => { i.src = i.dataset.src; delete i.dataset.src; });

function go(i) {
  i = Math.max(0, Math.min(views.length - 1, i));
  if (i === now) return;
  now = i;
  views.forEach((v, k) => { v.classList.toggle('before', k < i); v.classList.toggle('after', k > i); v.inert = k !== i; play(v, k === i); });
  wake(views[i]); wake(views[i + 1]);
  if (views[i].matches('.scene') && !views[i].querySelector('.media > *')) pick(views[i], 0);
  const act = views[i].dataset.tab;
  tabs.forEach(t => { const yes = t.dataset.tab === act; yes ? t.setAttribute('aria-current', 'true') : t.removeAttribute('aria-current'); if (yes) t.parentElement.scrollTo({ left: t.offsetLeft - (t.parentElement.clientWidth - t.offsetWidth) / 2, behavior: 'smooth' }); });
  back.disabled = i === 0; on.disabled = i === views.length - 1;
  document.body.dataset.tone = views[i].matches('.scene, .arrive, .live, .next') ? 'picture' : 'page';
  history.replaceState(null, '', i ? '#' + views[i].id : location.pathname);
}

function pick(view, k) {
  const all = [...view.querySelectorAll('.strip button')];
  if (k < 0 || k >= all.length) return;
  const b = all[k], film = b.dataset.kind === 'film', el = document.createElement(film ? 'video' : 'img');
  if (film) { Object.assign(el, { muted: true, loop: true, playsInline: true, poster: b.dataset.poster }); el.src = b.dataset.href; el.play().catch(() => {}); } else { el.src = b.dataset.href; el.alt = b.title; }
  const box = view.querySelector('.media'), old = [...box.children];
  box.append(el); spread(box, film ? b.dataset.poster : b.dataset.href);
  const show = () => { el.classList.add('in'); setTimeout(() => old.forEach(o => o.remove()), 500); };
  film ? show() : (el.decode?.() ?? Promise.resolve()).then(show, show);
  all.forEach((x, n) => x.setAttribute('aria-pressed', n === k));
  view.querySelector('.what').textContent = b.title;
  const s = b.parentElement; s.scrollTo({ left: b.offsetLeft - (s.clientWidth - b.offsetWidth) / 2, behavior: 'smooth' });
  const nextOne = all[k + 1]; if (nextOne && nextOne.dataset.kind !== 'film') new Image().src = nextOne.dataset.href;
}
const at = v => [...v.querySelectorAll('.strip button')].findIndex(b => b.getAttribute('aria-pressed') === 'true');

document.querySelectorAll('.scene').forEach(v => {
  v.querySelectorAll('.strip button').forEach((b, k) => { b.onclick = () => pick(v, k); });
  v.querySelector('.media').onclick = () => v.classList.toggle('whole');        // the picture alone, uncropped
});
tabs.forEach(t => t.addEventListener('click', e => { const i = views.findIndex(v => v.dataset.tab === t.dataset.tab); if (i >= 0) { e.preventDefault(); go(i); } }));
document.querySelectorAll('[data-see]').forEach(b => b.onclick = () => { const l = document.querySelector('.live'); go(views.indexOf(l)); l.dispatchEvent(new CustomEvent('see', { detail: b.dataset.see })); });
steer(d => go(now + d), d => views[now].matches('.scene') ? pick(views[now], at(views[now]) + d) : go(now + d));
const named = () => { const i = views.findIndex(v => '#' + v.id === location.hash); go(i < 0 ? 0 : i); };
addEventListener('hashchange', named); named();
requestAnimationFrame(() => requestAnimationFrame(() => document.body.classList.add('ready')));
window.deck = { go, views, get now() { return now; } };
