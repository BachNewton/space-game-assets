"""python ui/build/shots.py [screen ...] [--keys] : pictures of every screen as the sample page shows it, into ui/screens/<size>/, and a check that no text runs out of its element or over another."""
import os
import pathlib
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from browser import browser

PAGE = pathlib.Path(HERE, "..", "preview", "index.html").resolve().as_uri()
OUT = os.path.join(HERE, "..", "screens")
CHECK = """() => {const out=[], all=[...document.querySelectorAll('#stage svg.screen text')].filter(t=>t.getClientRects().length&&t.textContent.trim()), s=innerWidth/1920;
 const box=t=>{const r=t.getBoundingClientRect(),f=+t.getAttribute('font-size')*s;const h=r.height;return [r.left,r.top+h*.22,r.right,r.bottom-h*.22]};
 const B=all.map(box);
 for(let i=0;i<all.length;i++){const a=B[i]; if(a[0]<40*s||a[2]>1880*s||a[1]<30*s||a[3]>1050*s) out.push('edge: '+all[i].textContent);
  if(+all[i].getAttribute('font-size')<25) out.push('small: '+all[i].textContent);
  const g=all[i].closest('.item'); if(g){const p=g.querySelector('rect.plate'); if(p){const q=p.getBoundingClientRect(); if(a[2]>q.right+1||a[3]>q.bottom+4) out.push('leaves its plate: '+all[i].textContent)}}
  for(let j=i+1;j<all.length;j++){const b=B[j]; const w=Math.min(a[2],b[2])-Math.max(a[0],b[0]),h=Math.min(a[3],b[3])-Math.max(a[1],b[1]); if(w>1&&h>1) out.push('overlap: '+all[i].textContent+' / '+all[j].textContent)}}
 return out}"""


def main():
    want = [a for a in sys.argv[1:] if not a.startswith("--")]
    keys = "&keys" if "--keys" in sys.argv else ""
    with browser() as b:
        for w, h in ((1920, 1080), (1280, 720)):
            folder = os.path.join(OUT, f"{w}x{h}" + ("_keyboard" if keys else ""))
            os.makedirs(folder, exist_ok=True)
            page = b.new_page(viewport=dict(width=w, height=h))
            page.on("pageerror", lambda e: print("PAGE ERROR", e))
            page.on("requestfailed", lambda r: print("MISSING", r.url.split("/")[-1]))
            page.goto(PAGE + "?still" + keys)
            names = page.evaluate("SCREENS.map(s => s.id)")
            for n in names:
                if want and n not in want:
                    continue
                page.evaluate("n => show(n)", n)
                page.evaluate("async () => {await document.fonts.ready; const i=document.querySelector('#picture'); if (i.style.visibility !== 'hidden') await i.decode().catch(() => 0); await Promise.all([...document.querySelectorAll('#stage image')].map(i => i.decode ? i.decode().catch(() => 0) : 0))}")
                page.wait_for_timeout(350)
                page.screenshot(path=os.path.join(folder, n + ".png"), timeout=300000)
                if w == 1920:
                    for line in page.evaluate(CHECK):
                        print(n, line)
            page.close()
    print("PICTURES", len(want or names), "screens, 2 sizes")


if __name__ == "__main__":
    main()
