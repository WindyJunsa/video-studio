'use strict';
let bridge,library,current,player,tab='before',active=-1,loopIndex=-1,recorder,recordStream;
const $=s=>document.querySelector(s),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const time=t=>`${Math.floor(t/60).toString().padStart(2,'0')}:${Math.floor(t%60).toString().padStart(2,'0')}`;
let sceneStop=null,pendingSceneTime=null;
let captionKey='',sequenceAnswer='BDAC',linePage=0,videoRequested=false;const PAGE_SIZE=60;
const hideWord=ArmenianWords.install(i=>current?.cues[i]);
WatchView.install();
PreparationView.install();
LearningModes.install();
LessonBuilder.install();
const steps=[['before','01 Before'],['words','02 Language'],['details','03 Details'],['inference','04 Meaning'],['order','05 Sequence'],['dictation','06 Listen'],['shadow','07 Speak'],['grammar','08 Detective'],['rewrite','09 Create']];
function message(s){$('#status').textContent=s;}
function answerKey(key){return (current.workbookFingerprint?(current.workbookRevision||current.workbookFingerprint).slice(0,12)+':':'')+key;}
function field(key,prompt){key=answerKey(key);return `<div class="prompt"><label>${esc(prompt)}<textarea data-answer="${key}">${esc(current.answers?.[key]||'')}</textarea></label></div>`;}
function save(key,value){current.answers??={};current.answers[key]=value;bridge.answer(current.id,key,value);}
function openEpisode(id){if(recorder?.state==='recording'){message('Stop your recording before changing episode.');return;}sceneStop=null;pendingSceneTime=null;current=library.episodes.find(x=>x.id===id)||library.episodes[0];LearningModes.choose(current.id);active=-1;loopIndex=-1;captionKey='';linePage=0;videoRequested=false;hideWord();$('#loop').checked=false;WatchView.reset(false);mountVideo();render();}
function render(){
 LearningModes.render();
 renderScene();
 PreparationView.render();
 LessonBuilder.render();
 const focused=document.activeElement,answerFocus=focused?.dataset.answer,position=answerFocus?[focused.selectionStart,focused.selectionEnd]:null;
 $('#title').textContent=current.title;$('#episodes').innerHTML=LearningModes.episodes().map(e=>`<button class="${e.id===current.id?'selected':''}" data-episode="${esc(e.id)}">${esc(e.title)}<small style="display:block;opacity:.65">${e.cues.length} subtitle lines</small></button>`).join('');
 $('.eyebrow').textContent=current.channel?current.channel+' • '+(current.genre||'Armenian television'):'WATCH • LISTEN • CONNECT';
 let source=$('#caption-source');if(!source){source=document.createElement('p');source.id='caption-source';source.className='muted';$('.transcript .section-head').after(source);}source.textContent=current.captionSource||current.learningNote||'';
 $('#episodes').querySelectorAll('button').forEach(b=>b.onclick=()=>openEpisode(b.dataset.episode));$('#caption-status').textContent=current.status;$('#cue-count').textContent=`${current.cues.length} lines`;
 let recovery=$('#youtube-recovery');if(!recovery){recovery=document.createElement('div');recovery.id='youtube-recovery';recovery.className='empty';recovery.innerHTML='<p>YouTube needs a verification check for this download. Open this episode in the app, complete any check, then return to retry automatically.</p><button id="verify-youtube">Check YouTube access · then retry</button>';$('.prepare .toolbar').before(recovery);$('#verify-youtube').onclick=()=>bridge.verifyYouTube(current.id);}
 recovery.hidden=!current.youtubeVerificationRequired&&!/sign in to confirm|cookies are no longer valid/i.test(current.status||'');
 $('#verify-youtube').disabled=['running','queued'].includes(current.preparationState);
 if(!recovery.hidden&&current.preparationState==='needs-action')$('.prepare').open=true;
 $('#tabs').innerHTML=steps.map(([id,label])=>`<button data-tab="${id}" class="${tab===id?'active':''}">${label}</button>`).join('');$('#tabs').querySelectorAll('button').forEach(b=>b.onclick=()=>{if(recorder?.state==='recording'){message('Stop your recording before changing activity.');return;}tab=b.dataset.tab;$('#tabs').querySelectorAll('button').forEach(el=>el.classList.toggle('active',el===b));renderActivity()});renderLines();renderActivity();
 if(answerFocus){const el=[...document.querySelectorAll('[data-answer]')].find(x=>x.dataset.answer===answerFocus);if(el){el.focus({preventScroll:true});el.setSelectionRange(...position);}}
}
function renderLines(){const query=$('#search').value.toLowerCase();const hits=current.cues.map((c,i)=>({c,i})).filter(({c})=>(!query||(c.hy+' '+c.en+' '+LearningModes.pinyin(c)).toLowerCase().includes(query)));linePage=Math.max(0,Math.min(linePage,Math.ceil(hits.length/PAGE_SIZE)-1));$('#line-page').textContent=hits.length?`${linePage+1} / ${Math.ceil(hits.length/PAGE_SIZE)}`:'0 / 0';$('#prev-lines').disabled=linePage===0;$('#next-lines').disabled=(linePage+1)*PAGE_SIZE>=hits.length;$('#lines').innerHTML=current.cues.length?hits.slice(linePage*PAGE_SIZE,(linePage+1)*PAGE_SIZE).map(({c,i})=>`<article class="cue" data-cue="${i}"><button class="jump" data-seek="${i}">${time(c.start)} ↗ Replay</button><p class="armenian" lang="${current.language||'hy'}">${LearningModes.markup(c.hy,i)}</p>${LearningModes.pronunciation(c)}<p class="translation"${LearningModes.isEnglish()?' hidden':''}>${esc(c.en||'English translation not prepared')}</p><button class="edit" data-edit="${i}">Correct text</button></article>`).join(''):'<div class="empty">No subtitle track has been prepared for this video yet. Follow the guided preparation above the player to obtain subtitles. No invented dialogue is displayed.</div>';$('#lines').querySelectorAll('[data-seek]').forEach(b=>b.onclick=()=>seekCue(+b.dataset.seek));$('#lines').querySelectorAll('[data-edit]').forEach(b=>b.onclick=()=>{const i=+b.dataset.edit,c=current.cues[i],hy=prompt(current.language==='zh'?'Chinese':LearningModes.isEnglish()?'English':'Armenian',c.hy);if(hy===null)return;const en=LearningModes.isEnglish()?'':prompt('English',c.en);if(en!==null)bridge.editCue(current.id,i,hy,en)});}
function renderActivity(){let h='',w=current.workbook||{},cues=current.cues;const needing='<div class="empty">This activity needs actual timed subtitles. Prepare the transcript first; exercises will then use this episode’s lines.</div>';
 if(tab==='before')h='<p class="eyebrow">FIRST WATCH • SUBTITLES OPTIONAL</p><h2>Before you watch</h2><p>'+esc(w.summary||'Watch the opening once without reading. Identify the setting, speakers and the main situation.')+'</p>'+field('prediction',w.prediction||'What do you predict will happen? What clues support your prediction?')+'<h3>Cultural context</h3><p>'+esc(w.culture||'Notice forms of address, politeness and everyday customs. Separate what you observe from what you assume.')+'</p><p class="muted">'+esc(w.sourceNote||'Episode-specific notes can be added to the saved library JSON.')+'</p>';
 if(tab==='words'){h='<h2>Key language · meaning · try it</h2><p class="muted">Preparation vocabulary is labelled separately from phrases actually found in the captions.</p>';h+=(w.words||[]).map((v,i)=>`<div class="phrase"><b lang="hy">${esc(v.hy)}</b> — ${esc(v.en)}<small>Preparation vocabulary · not claimed as a quote</small>${field('word-'+i,'Use this word in your own Armenian sentence.')}</div>`).join('');h+=field('my-chunks','Collect five useful chunks from the transcript. Add their meaning and one personal example.');}
 if(tab==='details'){h='<h2>Catch the details</h2>'+field('who','Who is involved? Where are they? Add a timestamp as evidence.')+field('goal','What does each person want? What gets in the way?')+field('facts','Write three statements about what happened: two true and one false. Correct the false statement.')+'<p class="muted">Open observation tasks: there is no automatic score or unverified answer key.</p>';}
 if(tab==='inference')h='<h2>Read between the lines</h2>'+field('intent','Choose one line. What does it literally mean, and what might the speaker intend?')+field('tone','Replay it. Which stress, pause or change of pitch supports your interpretation?')+field('alternative','Give another possible interpretation. What additional evidence would help you decide?');
 if(tab==='order'){h='<h2>Director’s cut</h2>';if(cues.length<4)h+=needing;else{let indices=[0,1,2,3].map(i=>Math.floor(i*(cues.length-1)/3)),shuffled=[indices[2],indices[0],indices[3],indices[1]];h+='<p>Put these actual subtitle moments in chronological order (for example, B D A C).</p>'+shuffled.map((n,i)=>`<p><b>${'ABCD'[i]}.</b> <span lang="hy">${esc(cues[n].hy)}</span></p>`).join('')+field('sequence','Your order')+'<button id="check-order">Check order</button><p id="order-result" class="feedback"></p>';}}
 if(tab==='dictation'){h='<h2>Listen closely</h2>';if(!cues.length)h+=needing;else{h+='<p>Listen before revealing the line. Compare spelling, endings and connected speech.</p>';cues.slice(0,8).forEach((c,i)=>{h+=`<button data-listen="${i}">▶ Clip ${i+1} · ${time(c.start)}</button>`+field('dictation-'+i,'Write what you hear')+`<details class="reveal"><summary>Reveal source transcript</summary><p lang="hy">${esc(c.hy)}</p><p>${esc(c.en)}</p><small>Check any ASR draft against the audio; it is not an authoritative answer key.</small></details>`})}}
 if(tab==='shadow')h='<h2>Read → record → mimic → compare</h2><ol><li>Select a short subtitle line and record your first attempt.</li><li>Replay and loop the original. Notice stress, rhythm, pauses and emotion.</li><li>Record again, then compare both attempts.</li></ol><div class="toolbar"><button id="record">● Record attempt</button><button id="stop-record" disabled>Stop</button></div><div id="recordings"></div><p class="muted">Recordings remain in this session until you download them. Allow microphone access when prompted.</p>'+field('pronunciation','What improved? What do you want to practise next?');
 if(tab==='grammar')h='<h2>Language detective</h2><p>Use a real subtitle line; do not assume that an ASR transcription is grammatically correct.</p>'+field('grammar-line','Copy one sentence and identify the main verb, subject and tense.')+field('grammar-change','Change the person, tense or polarity. Rewrite the sentence and explain what changed.')+field('grammar-pattern','Find another example of the same pattern. Write a new sentence about your life.');
 if(tab==='rewrite')h='<h2>Make the language yours</h2>'+field('ending','Write a different ending or outcome in 3–5 Armenian sentences. Use three chunks from the episode.')+field('connection','Which character or idea did you connect with? Why?')+field('next','Choose one expression to use tomorrow. Write when and where you will use it.');
 if(LearningModes.isEnglish()&&!current.textbookUnit)h=h.replaceAll('Armenian','English');
 if(current.language==='zh'&&!current.workbookFingerprint)h=h.replace('your own Armenian sentence','your own Chinese sentence').replace('3–5 Armenian sentences','3–5 Chinese sentences');
 h=EnglishUnit.render()??generatedActivity(w,cues)??h;
 if(LearningModes.isEnglish()&&!current.textbookUnit)h='<p class="draft-notice">Transcript-based practice for this video. Your responses are open-ended; no generated answer key is claimed.</p>'+h;
 else if(!current.workbookFingerprint)h='<p class="draft-notice">'+esc(current.preparationState==='stale'?'Transcript changed. Regenerate the episode unit; these previous notes may be out of date.':'Episode-specific workbook pending. These are general practice prompts.')+'</p>'+h;
 $('#activity').innerHTML=h;if(current.language==='zh')$('#activity').querySelectorAll('[lang="hy"]').forEach(el=>el.lang='zh');$('#activity').querySelectorAll('[data-answer]').forEach(el=>el.oninput=()=>save(el.dataset.answer,el.value));$('#activity').querySelectorAll('[data-listen]').forEach(b=>b.onclick=()=>{ if(tab==='dictation')$('#english').checked=false;seekCue(+b.dataset.listen);});
 if($('#check-order'))$('#check-order').onclick=()=>$('#order-result').textContent=(current.answers?.[answerKey('sequence')]||'').toUpperCase().replace(/[^A-Z]/g,'')===sequenceAnswer?'Correct — '+sequenceAnswer.split('').join(' → ')+'.':'Try again. Replay the relevant moments in the transcript.';
 if($('#record')){$('#record').onclick=record;$('#stop-record').onclick=()=>recorder?.stop();}
 EnglishUnit.bind();
 WatchView.update(active,now());
}
function renderScene(){
 let bar=$('#scene-guide');
 if(!bar){
  bar=document.createElement('section');bar.id='scene-guide';
  bar.innerHTML='<div><strong></strong><small></small></div><button type="button">▶ Play scene</button>';
  $('.screen').before(bar);
  bar.querySelector('button').onclick=()=>{
   $('#loop').checked=false;loopIndex=-1;
   seek(current.scene.start);
  };
 }
 bar.hidden=!current.scene;
 if(!current.scene)return;
 bar.querySelector('button').textContent=videoRequested?'↻ Restart scene':'▶ Play scene';
 const {start,end}=current.scene;
 bar.querySelector('strong').textContent='大耳朵图图 · Big Ear Tutu   /   '+time(start)+' – '+time(Math.ceil(end));
 bar.querySelector('small').textContent='This lesson covers a '+Math.round(end-start)+'-second scene. Press Play after it pauses to continue the full episode.';
}
function mountVideo(){captionKey="";$('#load-video').hidden=!!current.localMedia;$('#load-video').textContent=current.scene?'▶ Play scene':'Load video';if(player?.destroy)player.destroy();player=null;if(!$('#player')){const holder=document.createElement('div');holder.id='player';$('#video-area').prepend(holder);}$('#hy').textContent=LearningModes.isEnglish()?'English subtitles appear here':(current.language==='zh'?'Chinese':'Armenian')+' subtitles appear here';$('#en').textContent=LearningModes.isEnglish()?'':'English translation appears beneath each line';const local=$('#local');local.pause();local.hidden=!current.localMedia;$('#video-note').textContent=current.localMedia?'Local media playback':'YouTube needs a working internet connection. If the player is unavailable, you can transcribe and play a local file.';if(current.localMedia){local.src='/data/'+encodeURIComponent(current.localMedia);$('#player').hidden=true;return;}$('#player').hidden=false;if(!current.videoId){$('#load-video').hidden=true;$('#player').hidden=true;$('#video-note').textContent='No video attached.';return;}if(!videoRequested){$('#video-note').textContent=current.scene?'Play the scene or choose any subtitle time to start.':'Click Load video when you are ready. YouTube stays idle until then.';$('#load-video').hidden=false;return;}$('#load-video').hidden=true;if(window.YT?.Player)player=new YT.Player('player',{videoId:current.videoId,playerVars:{...(current.scene?{start:Math.floor(pendingSceneTime??current.scene.start)}:{}),origin:location.origin,playsinline:1,rel:0,controls:0},events:{onReady:e=>{
 if(e?.target&&player!==e.target)return;
 $('#video-note').textContent='';
 if(current.scene){
  sceneStop=current.scene.end;
  if(pendingSceneTime!==null){
   const t=pendingSceneTime;pendingSceneTime=null;
   player.seekTo(t,true);player.playVideo();
  }
 }
},onStateChange:()=>WatchView.wake(),onError:e=>{$('#video-note').textContent='YouTube playback unavailable (code '+e.data+'). Read the YouTube message above: sign-in verification or playback restrictions may require action. You can also use local media.';}}});}
function now(){return current?.localMedia?$('#local').currentTime:player?.getCurrentTime?.()||0;}
function seek(t){
 if(current.scene&&!current.localMedia){
  sceneStop=t<current.scene.end?current.scene.end:null;
  if(!player?.seekTo){pendingSceneTime=t;if(!player&&(!videoRequested||window.YT?.Player||!$('#youtube-api')))$('#load-video').click();return;}
 }
 if(!current.localMedia&&!player){message('Load the video first, then replay this line.');return;}if(current.localMedia){$('#local').currentTime=t;$('#local').play().catch(()=>{});}else{player?.seekTo?.(t,true);player?.playVideo?.();}}
function seekCue(i){loopIndex=i;seek(current.cues[i].start);}
window.onYouTubeIframeAPIReady=()=>{if(current)mountVideo()};
window.onYouTubeSessionUpdated=()=>{if(!current||current.localMedia)return;if(videoRequested){mountVideo();message('YouTube session updated. The in-app player has reloaded.');}else message('YouTube session updated. Click Load video to play here.');};
function playbackTick(){if(!current||document.hidden)return;let t=now();if($('#clock').textContent!==time(t))$('#clock').textContent=time(t);if($('#loop').checked&&loopIndex>=0&&t>=current.cues[loopIndex].end){seek(current.cues[loopIndex].start);return;}if(sceneStop!==null&&t>=sceneStop&&player?.getPlayerState?.()===1){
   if(t-sceneStop<1.2)player.pauseVideo();
   sceneStop=null;
 }
 const i=WatchView.indexAt(current.cues,t);WatchView.update(i,t);if(i!==active){active=i;document.querySelectorAll('.cue').forEach(e=>e.classList.toggle('active',+e.dataset.cue===i));}const key=current.id+'|'+tab+'|'+i+'|'+(current.cues[i]?.hy||'');if(key!==captionKey){captionKey=key;hideWord();$('#hy').innerHTML=tab==='dictation'?'Listen first; reveal the transcript in the exercise below.':i<0?(current.cues.length?'…':'Captions not prepared'):LearningModes.markup(current.cues[i].hy,i);}const en=!LearningModes.isEnglish()&&$('#english').checked?(i<0?'':current.cues[i].en||'Translation not prepared'):'';if($('#en').textContent!==en)$('#en').textContent=en;}
setInterval(playbackTick,300);
async function record(){try{recordStream=await navigator.mediaDevices.getUserMedia({audio:true});let chunks=[];recorder=new MediaRecorder(recordStream);recorder.ondataavailable=e=>chunks.push(e.data);recorder.onstop=()=>{let blob=new Blob(chunks,{type:recorder.mimeType}),url=URL.createObjectURL(blob),box=document.createElement('div');box.innerHTML=`<audio controls src="${url}"></audio><a download="${current.language==='zh'?'chinese':LearningModes.isEnglish()?'english':'armenian'}-practice.webm" href="${url}">Save recording</a>`;$('#recordings')?.append(box);recordStream.getTracks().forEach(t=>t.stop());if($('#record')){$('#record').disabled=false;$('#stop-record').disabled=true;}};recorder.start();$('#record').disabled=true;$('#stop-record').disabled=false;}catch(e){message('Microphone unavailable: '+e.message)}}
function receiveEpisodePatch(raw){
 const patch=JSON.parse(raw),ep=library.episodes.find(e=>e.id===patch.id);if(!ep)return;
 const oldMedia=ep.localMedia,oldVideo=ep.videoId;
 Object.assign(ep,patch.changes);for(const key of patch.removed||[])delete ep[key];
 const entry=[...document.querySelectorAll('#episodes [data-episode]')].find(b=>b.dataset.episode===ep.id);if(entry?.querySelector('small'))entry.querySelector('small').textContent=ep.cues.length+' subtitle lines';
 if(!current||ep.id!==current.id)return;
 const keys=new Set([...Object.keys(patch.changes),...(patch.removed||[])]);
 if(keys.has('cues')||keys.has('workbook')||keys.has('workbookFingerprint')||keys.has('workbookRevision')){
  if(keys.has('cues'))WatchView.invalidate();
  if(recorder?.state!=='recording')render();
 }else{PreparationView.render();LessonBuilder.render();$('#caption-status').textContent=current.status;}
 if(oldMedia!==ep.localMedia||oldVideo!==ep.videoId){videoRequested=false;mountVideo();WatchView.reset();}
}
function start(data){library=data;openEpisode(current?.id||LearningModes.initial().id);window.__studioMetrics={readyMs:Math.round(performance.now()),dictionaryLoaded:!!window.ARMENIAN_DICTIONARY};bridge.reportReady?.(JSON.stringify(window.__studioMetrics));}
new QWebChannel(qt.webChannelTransport,channel=>{bridge=channel.objects.studio;if(typeof ChatGPTView!=="undefined")ChatGPTView.connect(bridge);PreparationView.connect(bridge);LessonBuilder.connect(bridge);bridge.episodeChanged?.connect(receiveEpisodePatch);bridge.load(s=>start(JSON.parse(s)));bridge.changed.connect(s=>{const oldMedia=current.localMedia,oldVideo=current.videoId,oldLanguage=current.language||'hy',oldIds=new Set(library.episodes.map(e=>e.id));library=JSON.parse(s);const added=library.episodes.find(e=>!oldIds.has(e.id));if(added&&(added.language||'hy')===oldLanguage){openEpisode(added.id);return;}current=library.episodes.find(e=>e.id===current.id)||library.episodes.at(-1);if(recorder?.state!=='recording')render();if(current.localMedia!==oldMedia||current.videoId!==oldVideo){videoRequested=false;mountVideo();WatchView.reset();}else WatchView.update(active,now(),true);});bridge.status.connect(message);message('Your workbook saves automatically on this computer.');});
let searchTimer;$('#search').oninput=()=>{clearTimeout(searchTimer);searchTimer=setTimeout(()=>{linePage=0;renderLines()},150)};$('#prev-lines').onclick=()=>{linePage--;renderLines()};$('#next-lines').onclick=()=>{linePage++;renderLines()};$('#back').onclick=()=>{const previous=WatchView.previousIndex(current.cues,now());if(previous>=0)seekCue(previous);else message('No spoken subtitle is available yet.');};$('#replay').onclick=()=>{if(active>=0)seekCue(active);else message('Select a timed line first.')};$('#speed').onchange=e=>{if(current.localMedia)$('#local').playbackRate=+e.target.value;else player?.setPlaybackRate?.(+e.target.value)};$('#loop').onchange=()=>{loopIndex=active;if(loopIndex<0){$('#loop').checked=false;message('Select a subtitle line before looping.')}};
$('#add').onclick=()=>$('#add-dialog').showModal();$('#cancel-add').onclick=()=>$('#add-dialog').close();$('#add-form').onsubmit=e=>{e.preventDefault();bridge.add($('#new-url').value,$('#new-title').value,current.language||'hy');$('#add-dialog').close();};$('#backup').onclick=()=>bridge.export();$('#fetch').onclick=()=>bridge.downloadSubtitles(current.id);$('#import-hy').onclick=()=>bridge.importSubtitles(current.id,current.language||'hy');$('#import-en').onclick=()=>bridge.importSubtitles(current.id,'en');$('#translate').onclick=()=>bridge.translate(current.id);$('#asr').onclick=()=>bridge.transcribe(current.id);$('#cancel-preparation').onclick=()=>bridge.cancelPreparation(current.id);
$('#load-video').onclick=()=>{if(current.scene&&pendingSceneTime===null)pendingSceneTime=current.scene.start;videoRequested=true;if(current.scene)renderScene();if(window.YT?.Player){mountVideo();return;}$('#load-video').textContent='Connecting…';if(!document.querySelector('#youtube-api')){const yt=document.createElement('script');yt.id='youtube-api';yt.src='https://www.youtube.com/iframe_api';yt.onerror=()=>{message('YouTube could not be reached. Check the proxy, then retry.');yt.remove();$('#load-video').textContent='Load video';};document.head.append(yt);}};$('#youtube-login').onclick=()=>{if(typeof ChatGPTView!=="undefined")ChatGPTView.close();bridge.signIn();};


$('#dictionary-info').onclick=()=>$('#dictionary-dialog').showModal();$('#close-dictionary').onclick=()=>$('#dictionary-dialog').close();

$('#community').onclick=()=>bridge.findCommunitySubtitles(current.id);
$('#subtitle-sources').onclick=()=>{$('#source-result').textContent=(current.subtitleSearchResults||[]).map(r=>r.provider+(r.language?' · '+r.language:'')+': '+r.status).join(' / ')||current.captionSource||'No subtitle search has been recorded for this episode yet.';$('#sources-dialog').showModal();};
$('#close-sources').onclick=()=>$('#sources-dialog').close();
for(const key of ['amara','files'])$('#source-'+key).onclick=()=>bridge.openSubtitleSource(key);

for(const provider of ['downsub','savesubs'])$('#'+provider).onclick=()=>bridge.openDownloader(current.id,provider);
