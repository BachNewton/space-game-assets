"""python ui/build/shots.py [screen ...] [--keys] [--lang=de] [--text=150] [--test]

Pictures of every screen as the sample page shows it, into ui/screens/<size>/, and a check that no text runs out of its box, off the screen or over another.
--test makes no pictures, but checks every text size in English, German, Finnish and a made-up language whose words are all a third longer.
"""
import os
import pathlib
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from browser import browser

PAGE = pathlib.Path(HERE, "..", "preview", "index.html").resolve().as_uri()
OUT = os.path.join(HERE, "..", "screens")
CHECK = """() => {const out=[], s=innerWidth/1920, T=[], R=e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom]}, cut=(a,b)=>[Math.max(a[0],b[0]),Math.max(a[1],b[1]),Math.min(a[2],b[2]),Math.min(a[3],b[3])];
 for(const t of document.querySelectorAll('#stage svg.screen text')){ if(!t.getClientRects().length||!t.textContent.trim()||t.classList.contains('drawn')) continue;
  let a=R(t); const h=a[3]-a[1]; a=[a[0],a[1]+h*.22,a[2],a[3]-h*.22];
  if(+t.getAttribute('font-size')<22) out.push('small: '+t.textContent);
  const sc=t.closest('.scroll'); let v=null; if(sc&&t.closest('.moving')){const q=sc.querySelector('clipPath rect'),k=sc.getScreenCTM(); v=[+q.getAttribute('x')*k.a+k.e,+q.getAttribute('y')*k.d+k.f]; v=[v[0],v[1],v[0]+q.getAttribute('width')*k.a,v[1]+q.getAttribute('height')*k.d];
   if(a[2]>v[2]+2) out.push('wider than its list: '+t.textContent); a=cut(a,v); if(a[3]-a[1]<2) continue}
  if(a[0]<40*s||a[2]>1880*s||a[1]<28*s||a[3]>1056*s) out.push('edge: '+t.textContent);
  const g=t.closest('.item')||t.closest('g[id]:not([id^=layer])'), p=g&&[...g.children].find(c=>c.classList.contains('plate')&&c.tagName==='rect'); if(p){const q=R(p), full=R(t), H=full[3]-full[1]; if(full[2]>q[2]+1||full[0]<q[0]-1||(!v&&(full[3]-H*.22>q[3]+2||full[1]+H*.22<q[1]-2))) out.push('leaves its box: '+t.textContent)}
  T.push([t,a])}
 for(let i=0;i<T.length;i++) for(let j=i+1;j<T.length;j++){const c=cut(T[i][1],T[j][1]); if(c[2]-c[0]>1&&c[3]-c[1]>1) out.push('overlap: '+T[i][0].textContent+' / '+T[j][0].textContent)}
 const P=[...document.querySelectorAll('#layer_panels>g[id],#layer_prompts>g[id]')].map(g=>[g.id,[...g.querySelectorAll('rect')].find(r=>/plate|ground/.test(r.getAttribute('class')||''))]).filter(p=>p[1]&&p[0]).map(([n,r])=>[n,R(r)]);
 for(let i=0;i<P.length;i++) for(let j=i+1;j<P.length;j++){const c=cut(P[i][1],P[j][1]); if(c[2]-c[0]>3&&c[3]-c[1]>3) out.push('boxes meet: '+P[i][0]+' / '+P[j][0])}
 for(const [t,a] of T){const g=t.closest('#layer_panels>g[id],#layer_prompts>g[id]'); if(t.closest('#layer_world')) for(const [n,r] of P){const c=cut(a,r); if(c[2]-c[0]>3&&c[3]-c[1]>3) out.push('behind a box: '+t.textContent+' / '+n)}}
 return [...new Set(out)]}"""
READY = "async () => {await document.fonts.ready; const i=document.querySelector('#picture'); if (i.style.visibility !== 'hidden') await i.decode().catch(() => 0); await Promise.all([...document.querySelectorAll('#stage image')].map(i => i.decode ? i.decode().catch(() => 0) : 0))}"


def start(b, w, h, keys, lang, text):
    page = b.new_page(viewport=dict(width=w, height=h))
    page.on("pageerror", lambda e: print("PAGE ERROR", e))
    page.on("requestfailed", lambda r: print("MISSING", r.url.split("/")[-1]))
    page.goto(f"{PAGE}?still&lang={lang}&text={text}" + ("&keys" if keys else ""))
    page.wait_for_function("SCREENS.length && svg")
    return page, page.evaluate("SCREENS.map(s => s.id)")


def main():
    want = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = dict((a[2:].split("=") + [True])[:2] for a in sys.argv[1:] if a.startswith("--"))
    lang, text, keys, bad = opt.get("lang", "en"), opt.get("text", "100"), "keys" in opt, 0
    with browser() as b:
        if "test" in opt:
            for l, t, k in [(l, t, k) for l in ("en", "de", "fi", "long") for t in ("100", "125", "150") for k in (False, True) if l != "long" or t == "100"]:
                page, names = start(b, 1920, 1080, k, l, t)
                n0 = bad
                for n in names:
                    if want and n not in want:
                        continue
                    page.evaluate("async n => {show(n, true, true); await document.fonts.ready}", n)
                    for line in page.evaluate(CHECK):
                        bad += 1
                        print(l, t, "keys" if k else "pad", n, line)
                page.close()
                print("TESTED", l, t, "keyboard" if k else "controller", bad - n0)
            print("TEST", "passed" if not bad else f"{bad} problems")
            sys.exit(bool(bad))
        for w, h in ((1920, 1080),) if lang != "en" or text != "100" else ((1920, 1080), (1280, 720)):
            folder = os.path.join(OUT, f"{w}x{h}" + ("_keyboard" if keys else "") + (f"_{lang}" if lang != "en" else "") + (f"_text{text}" if text != "100" else ""))
            os.makedirs(folder, exist_ok=True)
            page, names = start(b, w, h, keys, lang, text)
            for n in names:
                if want and n not in want:
                    continue
                page.evaluate("n => show(n, true, true)", n)
                page.evaluate(READY)
                page.wait_for_timeout(250)
                page.screenshot(path=os.path.join(folder, n + ".png"), timeout=300000)
                if w == 1920:
                    for line in page.evaluate(CHECK):
                        print(n, line)
            page.close()
    print("PICTURES", len(want or names), "screens")


if __name__ == "__main__":
    main()
