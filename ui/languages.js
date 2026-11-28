'use strict';
const LearningModes=(()=>{
 const q=s=>document.querySelector(s);
 let mode='hy';try{mode=localStorage.getItem('learning-language')==='en'?'en':'hy';}catch{}
 let selected={};try{selected=JSON.parse(localStorage.getItem('learning-episodes')||'{}');}catch{}
 let prepareIntro,prepareNote;
 const isEnglish=()=>typeof current!=='undefined'&&current?.language==='en';
 function episodes(){return library.episodes.filter(e=>(e.language||'hy')===mode);}
 function install(){
  const brand=q('.brand');brand.outerHTML='<button class="brand" id="language-switch" type="button" title="Switch learning language"><span class="brand-mark"><img src="assets/logo-bold-v7.png" alt="Video Studio logo"></span><span>VIDEO STUDIO<small id="learning-language">Armenian</small><small class="switch-hint">Click logo to switch language ⇄</small></span></button>';
  q('#language-switch').onclick=()=>{
   if(recorder?.state==='recording'){message('Stop your recording before switching language.');return;}
   const next=mode==='hy'?'en':'hy',available=library.episodes.filter(e=>(e.language||'hy')===next);
   if(!available.length){message('No '+(next==='en'?'English':'Armenian')+' unit is installed.');return;}
   mode=next;try{localStorage.setItem('learning-language',mode);}catch{}
   tab='before';q('#search').value='';openEpisode(available.find(e=>e.id===selected[mode])?.id||available[0].id);
   message((mode==='en'?'English':'Armenian')+' learning · your answers save automatically.');
  };
  const ps=q('.prepare').querySelectorAll(':scope > p');prepareIntro=ps[0]?.innerHTML;prepareNote=ps[1]?.innerHTML;
  const tools=document.createElement('div');tools.id='english-media-tools';tools.className='toolbar';tools.hidden=true;
  tools.innerHTML='<button id="attach-episode">Attach your episode video</button><button id="change-english-video">Use another YouTube video</button><button id="view-textbook">Read original textbook</button>';
  q('.prepare').append(tools);
  const quick=document.createElement('div');quick.id='quick-preparation';quick.className='quick-preparation';
  quick.innerHTML='<button id="auto-prepare-subtitles">Auto prepare subtitles</button><span id="quick-preparation-note"></span>';
  q('.screen').before(quick);
  q('#auto-prepare-subtitles').onclick=()=>{q('.prepare').open=true;bridge.downloadSubtitles(current.id);};
  q('#attach-episode').onclick=()=>bridge.attachMedia(current.id);
  q('#change-english-video').onclick=()=>{const url=prompt('YouTube URL for this unit. Changing the video clears its old subtitle timings. Your exercise answers are kept.');if(url)bridge.setEpisodeVideo(current.id,url);};
  const dialog=document.createElement('dialog');dialog.id='textbook-dialog';dialog.innerHTML='<h2>Practice Book · Unit 4</h2><p>Original text from your supplied PDF. The learning activities are available in the tabs below the player.</p><div id="textbook-pages"></div><button id="close-textbook">Close</button>';document.body.append(dialog);
  q('#close-textbook').onclick=()=>dialog.close();
  q('#view-textbook').onclick=async()=>{dialog.showModal();if(q('#textbook-pages').textContent)return;try{const r=await fetch('assets/practice-book-unit4.txt');if(!r.ok)throw Error('Could not read the local textbook.');q('#textbook-pages').textContent=await r.text();}catch(e){q('#textbook-pages').textContent=e.message;}};
 }
 function choose(id){
  const e=library.episodes.find(e=>e.id===id);if(!e)return;
  mode=e.language||'hy';selected[mode]=id;
  try{localStorage.setItem('learning-language',mode);localStorage.setItem('learning-episodes',JSON.stringify(selected));}catch{}
  bridge?.selectLearningEpisode?.(id);
 }
 function initial(){
  if(library.learningView){mode=library.learningView.language==='en'?'en':'hy';selected={...selected,...library.learningView.episodes};}else{mode='hy';selected={};}
  return episodes().find(e=>e.id===selected[mode])||episodes()[0]||library.episodes[0];
 }
 function render(){
  const en=isEnglish();document.body.dataset.learningLanguage=en?'en':'hy';
  q('#learning-language').textContent=en?(current.textbookUnit?'English · textbook unit 4':'English · video practice'):'Armenian · one scene at a time';
  q('#language-switch').setAttribute('aria-label','Learning '+(en?'English':'Armenian')+'. Switch to '+(en?'Armenian':'English'));
  document.title='Video Studio · '+(en?'English':'Armenian');
  q('#dictionary-info').hidden=en;q('#english').closest('label').hidden=en;
  q('#add').hidden=false;q('#add').textContent='＋ Add an '+(en?'English':'Armenian')+' video';
  for(const id of ['downsub','savesubs','community','subtitle-sources','import-hy','translate'])q('#'+id).hidden=en;
  q('#import-en').textContent=en?'Import English subtitles · SRT / VTT':'Import English SRT / VTT';
  q('#fetch').textContent=en?'Auto prepare subtitles / retry':'Auto prepare / retry';
  const busy=['running','queued','cancelling'].includes(current.preparationState);
  q('#auto-prepare-subtitles').textContent=busy?'Preparing…':en?'Auto prepare subtitles':'Auto prepare episode';
  q('#auto-prepare-subtitles').disabled=busy;q('#fetch').disabled=busy;
  q('#quick-preparation-note').textContent=en?'Find English captions automatically; generate from audio if needed.':'Prepare Armenian subtitles, English meanings and this episode’s unit.';
  q('#asr').textContent=en?'Generate English subtitles from a file':'Transcribe a local video / audio';
  q('#english-media-tools').hidden=!en;q('#view-textbook').hidden=!current.textbookUnit;
  q('.lyrics-tip').textContent=en?'Click a time to replay · English text only':'Click a time to replay · hover a word for English';
  q('.lyrics-panel').setAttribute('aria-label',en?'Synchronized English subtitles':'Synchronized bilingual subtitles');
  q('.prepare summary').firstChild.textContent=en?'English video & subtitles ':'Subtitles & episode preparation ';
  const ps=q('.prepare').querySelectorAll(':scope > p');
  ps[0].innerHTML=en?'<b>Textbook unit 4:</b> the official Friends compilation is a scene sampler, not the full episode. Attach your own S3E2 video and matching English subtitles to use the complete unit.':prepareIntro;
  ps[1].innerHTML=en?'English subtitles are plain text. Fetch captions from YouTube, import SRT / VTT, or generate them from audio. No dictionary or word-by-word translation is used. The textbook exercises and your answers are kept when subtitles change. Full-episode timestamps do not match the compilation.':prepareNote;
  let media=q('#english-media-label');if(!media){media=document.createElement('p');media.id='english-media-label';media.className='muted';q('.screen').before(media);}media.hidden=!en;media.textContent=en?current.mediaLabel||'English video':'';
 }
 function markup(text,index){return isEnglish()?esc(text):ArmenianWords.markup(text,index);}
 return {install,render,choose,initial,episodes,isEnglish,markup};
})();
