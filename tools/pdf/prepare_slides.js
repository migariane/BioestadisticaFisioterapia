// Prepara la vista de impresión (?print-pdf) de un tema: cada diapositiva cabe en su página,
// las que no caben continúan en otra «(cont.)» y el código R plegado se devuelve para el anexo.
(part)=>{
 const H=828, LIM=H-48, log=[], code=[];
 const pages=[...document.querySelectorAll('.pdf-page')];
 let resumen=false;
 pages.forEach((p,i)=>{
  const s=p.querySelector('section'); if(!s) return;
  const ttl=((s.querySelector('h1,h2,h3')||{}).textContent||'').trim();
  s.querySelectorAll('.fragment').forEach(e=>e.classList.add('visible'));
  // una foto externa que no carga se quita, para no dejar el icono de imagen rota
  s.querySelectorAll('img').forEach(e=>{ if(e.complete&&!e.naturalWidth){log.push(['img',i+1,ttl,e.src]);(e.closest('figure')||e.closest('p')||e).remove()} });
  {const tw=document.createTreeWalker(s,4);let n;while(n=tw.nextNode())if(n.data.includes('Clica en «Mostrar código R»'))n.data=n.data.replace('Clica en «Mostrar código R» para ver el análisis completo','El código R completo está en el anexo final')}
  s.querySelectorAll('aside.notes').forEach(e=>e.remove());
  const det=[...s.querySelectorAll('details')].filter(d=>d.querySelector('pre'));
  if(/^Código del Tema/.test(ttl)) resumen=true; else if(/^Ejercicio|^Referencias/.test(ttl)) resumen=false;
  // código que forma parte del texto («Firma de testp():») o resumen final: se deja en la diapositiva
  for(const d of [...det]){const cell=d.closest('.cell')||d, prev=cell.previousElementSibling;
   const out=cell.querySelector('.cell-output,.cell-output-display');
   if(resumen||(!out&&prev&&/:$/.test(prev.textContent.trim()))){const m=d.querySelector('summary');m&&m.remove();d.replaceWith(...d.childNodes);det.splice(det.indexOf(d),1);log.push(['inline',i+1,ttl])}}
  if(det.length){
   const c=s.cloneNode(true); c.querySelectorAll('details,h1,h2,h3').forEach(e=>e.remove());
   const has=c.textContent.trim().length>40||c.querySelector('img,svg,table');
   if(has) det.forEach(d=>{const t=d.querySelector('pre').textContent.trim(); if(t) code.push({ttl,html:d.querySelector('pre').outerHTML}); d.remove()});
   else {det.forEach(d=>{const m=d.querySelector('summary');m&&m.remove();d.replaceWith(...d.childNodes)});log.push(['open',i+1,ttl])}
  }
  s.querySelectorAll('pre,pre code').forEach(e=>{e.style.maxHeight='none';e.style.overflow='visible';e.style.whiteSpace='pre-wrap'});
  s.querySelectorAll('.cell-output pre').forEach(e=>{e.style.fontSize='15px';e.style.lineHeight='1.25';const c=e.querySelector('code');if(c){c.style.fontSize='15px';c.style.lineHeight='1.25'}});
  if(!s.textContent.trim()&&!s.querySelector('img,svg')){log.push(['vacia',i+1]);p.remove();return}
  if(ttl=='Tabla de contenidos'){const u=[...s.querySelectorAll('ul')].find(e=>!e.parentElement.closest('ul'));if(u){u.style.columns='2';u.style.columnGap='40px';u.style.width='95%';u.style.maxWidth='none';u.style.display='block'}}
  const w=document.createElement('div'); while(s.firstChild) w.appendChild(s.firstChild); s.appendChild(w);
  s.style.minHeight='0'; s.style.height='auto'; s.style.maxHeight='none'; s.style.overflow='visible';
  const fit=(p,s,w,cont)=>{
   let k=1; const h=()=>{const pr=s.getBoundingClientRect();let b=pr.bottom;w.querySelectorAll('*').forEach(e=>{if(e.closest('mjx-container')&&e.tagName!='MJX-CONTAINER')return;const r=e.getBoundingClientRect();if(r.width&&r.height)b=Math.max(b,r.bottom)});return b-pr.top};
   while(h()>LIM-10&&k>0.3){k-=0.03;w.style.zoom=k}
   if(k<0.66&&ttl!='Tabla de contenidos'){ w.style.zoom=1; let u; do{u=[...w.children].find(e=>e.tagName=='DIV'&&e.children.length&&!e.matches('.callout,.formula-box')&&Math.max(e.getBoundingClientRect().height,...[...e.children].map(c=>c.getBoundingClientRect().height))>LIM*0.7); if(u){[...u.childNodes].forEach(n=>{if(n.nodeType==3&&n.textContent.trim()){const q=document.createElement('p');n.replaceWith(q);q.append(n)}});u.replaceWith(...u.childNodes)}}while(u); w.querySelectorAll(':scope>.cell-output-display').forEach(e=>{if(e.querySelector('img')&&w.querySelectorAll(':scope>.cell-output-display').length>2){e.style.display='inline-block';e.style.width='49%'}}); w.style.zoom=k }
   const kids=[...w.children];
   if(k<0.66&&kids.length>=3&&ttl!='Tabla de contenidos'){
    w.style.zoom=1; const top=kids[0].getBoundingClientRect().top,tot=kids[kids.length-1].getBoundingClientRect().bottom-top;
    let j=1,best=1e9; for(let q=2;q<kids.length;q++){const d=Math.abs(kids[q].getBoundingClientRect().top-top-tot/2)+(/^H[1-6]$/.test(kids[q-1].tagName)||/:$/.test(kids[q-1].textContent.trim())?250:0); if(d<best){best=d;j=q}}
    if(j>1){
     const p2=p.cloneNode(true), s2=p2.querySelector('section'), w2=s2.firstElementChild; p2.querySelectorAll('[id]').forEach(e=>{if(!e.closest('svg'))e.removeAttribute('id')}); s2.removeAttribute('id');
     [...w2.children].forEach((e,q)=>{if(q<j&&q>0)e.remove()}); kids.forEach((e,q)=>{if(q>=j)e.remove()});
     const t=w2.children[0]; if(/^H[1-6]$/.test(t.tagName)&&!/\(cont\.\)$/.test(t.textContent)) t.append(' (cont.)');
     p.after(p2); p2.style.height=H+'px'; p2.style.overflow='hidden'; log.push(['parte',i+1,ttl]); fit(p,s,w); fit(p2,s2,w2); return;
    }}
   if(h()>LIM-10) log.push(['DESBORDA',i+1,ttl]);
   if(k<0.66) log.push(['zoom',i+1,+k.toFixed(2),ttl,kids.length]);
   s.style.top=Math.max(10,(LIM-h())/2)+'px';
  };
  fit(p,s,w);
  p.style.height=H+'px'; p.style.overflow='hidden';
 });
 document.querySelectorAll('.pdf-page [id]').forEach(e=>{ if(!e.closest('svg')&&!e.closest('mjx-container')) e.id=part+'-'+e.id });
 document.querySelectorAll('.pdf-page a[href]').forEach(a=>{const h=a.getAttribute('href'); if(h.startsWith('#')) a.setAttribute('href','#'+part+'-'+h.replace(/^#\/?/,'')); else if(a.href.includes('127.0.0.1')) a.href='https://migariane.github.io/BioestadisticaFisioterapia/'+h.replace(/^\.?\//,'')});
 return {n:document.querySelectorAll('.pdf-page').length,log,code};
}
