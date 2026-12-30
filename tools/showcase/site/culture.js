// A culture's page: films play while they are on screen, pictures open large, and every scene can open its model in the hangar.
const seen = new IntersectionObserver(es => es.forEach(e => { e.isIntersecting ? e.target.play().catch(() => {}) : e.target.pause(); }), { threshold: .15 });
document.querySelectorAll('video').forEach(v => seen.observe(v));

const shots = [...document.querySelectorAll('a.shot')];
if (shots.length) {
  const d = document.createElement('dialog');
  d.innerHTML = '<img alt=""><div><span></span><button type="button">Previous</button><button type="button">Next</button><button type="button">Close</button></div>';
  document.body.append(d);
  const im = d.querySelector('img'), say = d.querySelector('span'), [back, on, shut] = d.querySelectorAll('button');
  let i = 0;
  const go = k => { i = (k + shots.length) % shots.length; im.src = shots[i].href; im.alt = say.textContent = shots[i].dataset.name; };
  shots.forEach((a, k) => a.addEventListener('click', e => { if (e.ctrlKey || e.metaKey || e.shiftKey) return; e.preventDefault(); go(k); d.showModal(); }));
  back.onclick = () => go(i - 1); on.onclick = im.onclick = () => go(i + 1); shut.onclick = () => d.close();
  d.addEventListener('keydown', e => { if (e.key === 'ArrowLeft') go(i - 1); if (e.key === 'ArrowRight') go(i + 1); });
}

const acts = [...document.querySelectorAll('.acts a')];
const spy = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) acts.forEach(a => a.hash === '#' + e.target.id ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current')); }), { rootMargin: '-45% 0px -50%' });
acts.forEach(a => { const t = document.querySelector(a.hash); t && spy.observe(t); });

document.querySelectorAll('[data-see]').forEach(b => b.onclick = () => { const l = document.querySelector('.live'); l.scrollIntoView({ behavior: 'smooth' }); l.dispatchEvent(new CustomEvent('see', { detail: b.dataset.see })); });
