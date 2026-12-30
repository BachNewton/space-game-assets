// a film or picture much slimmer than the screen is shown whole, and its outer edges are stretched to fill the sides
const fit = el => {
  const box = el.parentElement, w = el.naturalWidth || el.videoWidth || 16, h = el.naturalHeight || el.videoHeight || 9;
  if (!box) return;
  const slim = box.clientWidth / el.clientHeight > w / h * 1.15;
  el.style.setProperty('--shape', w / h); el.classList.toggle('slim', slim); if (el === box.querySelector(':scope>:is(img,video):last-of-type')) box.classList.toggle('sides', slim);
};
export function spread(el, edge) {
  el.parentElement.style.setProperty('--back', `url("${new URL(edge, location.href).href}")`);
  el.addEventListener(el.tagName === 'VIDEO' ? 'loadedmetadata' : 'load', () => fit(el)); fit(el);
}
for (const m of document.querySelectorAll('.view>:is(video,img)')) spread(m, m.getAttribute('poster') || m.dataset.src || m.getAttribute('src'));
addEventListener('resize', () => document.querySelectorAll('.view>:is(video,img),.media>*').forEach(fit));

// The site is steered, not scrolled: wheel, swipe, arrow keys and the two round buttons all come here.
export function steer(step, side = step) {                                       // step(1 or -1) moves on or back, side(1 or -1) moves within a view
  let fired = 0, last = 0, size = 0, from = null;
  const room = (el, d) => {                                                      // text longer than a small screen moves first
    for (; el && el !== document.body; el = el.parentElement) if (el.matches?.('.long') && (d > 0 ? el.scrollTop + el.clientHeight < el.scrollHeight - 2 : el.scrollTop > 2)) return true;
  };
  const taken = e => document.body.classList.contains('turning') || e.target.closest?.('canvas.own, .charted #sky, .pick, .clips');
  addEventListener('wheel', e => {
    if (e.ctrlKey || e.defaultPrevented || taken(e) || room(e.target, e.deltaY)) return;
    const now = performance.now(), quiet = now - last > 110, power = Math.abs(e.deltaY) + Math.abs(e.deltaX), rise = power > size * 1.5 + 6;
    last = now; size = power;
    if (power < 4 || now - fired < 650 || !(quiet || rise || now - fired > 1500)) return;   // one turn of the wheel, or one push on a trackpad, is one step
    fired = now;
    Math.abs(e.deltaX) > Math.abs(e.deltaY) ? side(Math.sign(e.deltaX)) : step(Math.sign(e.deltaY));
  }, { passive: true });
  addEventListener('touchstart', e => { from = e.touches.length === 1 && !taken(e) ? [e.touches[0].clientX, e.touches[0].clientY, e.target] : null; }, { passive: true });
  addEventListener('touchend', e => {
    if (!from) return;
    const x = from[0] - e.changedTouches[0].clientX, y = from[1] - e.changedTouches[0].clientY, strip = from[2].closest?.('.strip, .tabs'), el = from[2]; from = null;
    if (Math.abs(y) > 44 && Math.abs(y) > Math.abs(x)) { if (!room(el, y)) step(Math.sign(y)); } else if (Math.abs(x) > 44 && !strip) side(Math.sign(x));
  }, { passive: true });
  addEventListener('keydown', e => {
    if (e.ctrlKey || e.altKey || e.metaKey || taken(e)) return;
    const d = { ArrowDown: 1, PageDown: 1, ArrowUp: -1, PageUp: -1 }[e.key], s = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (d) { e.preventDefault(); step(d); } else if (s) { e.preventDefault(); side(s); }
  });
  document.querySelector('.helm .back')?.addEventListener('click', () => step(-1));
  document.querySelector('.helm .on')?.addEventListener('click', () => step(1));
}
