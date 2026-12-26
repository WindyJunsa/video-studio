'use strict';
// Offline Wiktionary fallback plus per-cue, contextual Codex glosses.
const ArmenianWords=(()=>{
 let lex,index,loading;
 const norm=s=>s.toLowerCase().replace(/[՜՛՞]/g,'').replace(/եւ/g,'և');
 const escape=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 function dictionary(){
  if(index)return;
  lex=window.ARMENIAN_DICTIONARY;
  if(lex){index=new Map();Object.keys(lex).forEach(k=>index.set(norm(k),k));}
 }
 function loadDictionary(){
  if(!loading)loading=new Promise(resolve=>{
   const script=document.createElement('script');script.src='dictionary.js';
   script.onload=()=>{dictionary();resolve(true);};
   script.onerror=()=>{loading=null;script.remove();resolve(false);};document.head.append(script);
  });
  return loading;
 }
 function lookup(surface,cue){
  const key=norm(surface),context=cue?.words?.find(w=>norm(w.surface)===key);
  if(context)return {lemma:context.lemma,meaning:context.meaning,source:context.uncertain?'Uncertain transcript token · check the audio':'Contextual meaning · AI draft'};
  dictionary();
  if(!index)return {lemma:surface,meaning:'Loading the offline dictionary…',source:'Local dictionary',pending:true};
  if(index.has(key)){const head=index.get(key),entry=lex[head];return {lemma:head,meaning:entry.definitions.join('; '),source:'Offline Wiktionary · meanings depend on context',url:'https://en.wiktionary.org/wiki/'+encodeURIComponent(head)+'#Armenian'};}
  // Conservative suggestions only. Armenian inflection cannot be solved by suffix stripping alone.
  for(const suffix of ['ներում','ներից','ներով','ներին','ների','ները','ում','ից','ով','ին','ը','ն']){
   if(key.endsWith(suffix)&&key.length>suffix.length+2&&index.has(key.slice(0,-suffix.length))){
    const head=index.get(key.slice(0,-suffix.length));return {lemma:head,meaning:lex[head].definitions.join('; '),source:'Possible base form · inferred, not verified'};
   }
  }
  return {lemma:surface,meaning:'No offline match. Prepare this episode for a contextual meaning.',source:'Unknown word · no translation guessed'};
 }
 function markup(text,cueIndex){return String(text).split(/([Ա-Ֆա-ֆև]+(?:[՜՛՞][Ա-Ֆա-ֆև]*)*)/g).map((s,i)=>i%2?`<span class="hy-word" tabindex="0" role="button" data-word="${escape(s)}" data-word-cue="${cueIndex}" aria-label="English meaning of ${escape(s)}">${escape(s)}</span>`:escape(s)).join('');}
 function install(getCue){
  const tip=document.createElement('div');tip.id='word-tooltip';tip.className='word-tooltip';tip.setAttribute('role','tooltip');tip.hidden=true;document.body.append(tip);let owner,hideTimer;
  const hide=()=>{tip.hidden=true;owner?.removeAttribute('aria-describedby');owner=null;};
  function show(el){if(!el)return;clearTimeout(hideTimer);owner?.removeAttribute('aria-describedby');owner=el;const cue=getCue(+el.dataset.wordCue),token=cue?.words?.[el.dataset.token];
  const d=token?{lemma:token.pinyin||token.lemma,meaning:token.meaning,source:'Mandarin · contextual meaning'}:lookup(el.dataset.word,cue);if(d.pending)loadDictionary().then(ok=>{if(owner===el){if(ok)show(el);else tip.textContent='Offline dictionary could not load. Hover again to retry.';}});tip.lang=token?'zh':'hy';tip.innerHTML=`<strong>${escape(el.dataset.word)}</strong><span class="word-lemma">${escape(d.lemma)}</span><p>${escape(d.meaning)}</p><small>${escape(d.source)}</small>${d.url?`<a style="color:#d2e9dd" href="${escape(d.url)}" target="_blank">Wiktionary entry & contributors ↗</a>`:''}`;tip.hidden=false;el.setAttribute('aria-describedby','word-tooltip');const r=el.getBoundingClientRect();tip.style.left=Math.max(8,Math.min(r.left,innerWidth-tip.offsetWidth-12))+'px';tip.style.top=Math.max(8,Math.min(r.bottom+8,innerHeight-tip.offsetHeight-12))+'px';}
  document.addEventListener('pointerover',e=>{const el=e.target.closest('.hy-word');if(el)show(el);else if(!tip.contains(e.target))hideTimer=setTimeout(hide,150);});
  tip.addEventListener('pointerenter',()=>clearTimeout(hideTimer));tip.addEventListener('pointerleave',hide);
  document.addEventListener('focusin',e=>{const el=e.target.closest('.hy-word');if(el)show(el);else hide();});
  document.addEventListener('click',e=>{const el=e.target.closest('.hy-word');if(el)show(el);else if(!tip.contains(e.target))hide();});
  document.addEventListener('keydown',e=>{if(e.key==='Escape')hide();if((e.key==='Enter'||e.key===' ')&&e.target.matches('.hy-word')){e.preventDefault();show(e.target);}});
  window.addEventListener('scroll',hide,true);return hide;
 }
 return {lookup,markup,install,norm};
})();
