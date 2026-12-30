(()=>{const L=[...document.querySelectorAll('.shots a')];if(!L.length)return;const d=document.createElement('dialog');d.innerHTML='<img alt=""><div><button>Previous</button><span></span><button>Next</button><button>Close</button></div>';document.body.append(d);
const im=d.querySelector('img'),s=d.querySelector('span'),[p,n,c]=d.querySelectorAll('button');let i=0;const go=k=>{i=(k+L.length)%L.length;im.src=L[i].href;im.alt=s.textContent=L[i].textContent};
L.forEach((a,k)=>a.addEventListener('click',e=>{if(e.ctrlKey||e.metaKey||e.shiftKey)return;e.preventDefault();go(k);d.showModal()}));p.onclick=()=>go(i-1);n.onclick=()=>go(i+1);c.onclick=()=>d.close();im.onclick=()=>go(i+1);
d.addEventListener('keydown',e=>{if(e.key=='ArrowLeft')go(i-1);if(e.key=='ArrowRight')go(i+1)})})();
