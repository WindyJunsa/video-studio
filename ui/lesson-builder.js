/* One guided preparation surface; the native pipeline owns retrieval and generation. */
const LessonBuilder=(()=>{
 const q=s=>document.querySelector(s),states=new Map();
 let api,account={connected:false},pending=null;
 const choice=()=>q('#provider-choice')?.value||'chatgpt';
 const manual=()=>choice()!=='chatgpt'&&!choice().endsWith('-api');
 const missingKey=()=>choice().endsWith('-api')&&q('#provider-choice').dataset.key!=='yes';
 const modelLabel=()=>q('#provider-choice')?.selectedOptions[0]?.textContent||'ChatGPT';
 const busy=ep=>['running','queued','cancelling'].includes(ep.preparationState);
 const complete=ep=>!!ep.cues?.length&&ep.preparationState==='ready'&&(ep.language==='en'||!!ep.workbook);
 function state(ep){if(!states.has(ep.id))states.set(ep.id,{step:complete(ep)?4:0,method:'auto',source:'current',url:'',choice:'continue',waiting:false});return states.get(ep.id);}
 function install(){
  const panel=document.createElement('details');panel.open=true;panel.id='lesson-builder';panel.setAttribute('aria-labelledby','builder-heading');
  panel.innerHTML=`<summary class="builder-heading"><div><p class="eyebrow">GUIDED PREPARATION</p><h2 id="builder-heading">Build your lesson</h2></div><div class="builder-heading-meta"><span id="builder-count"></span><span id="builder-toggle">Hide preparation ▴</span></div></summary><ol id="builder-path" aria-label="Lesson preparation steps"></ol><div id="builder-body"></div><div id="builder-progress"></div><div class="builder-bottom"><p id="builder-hint" role="status"></p><button id="builder-next">Next step <span aria-hidden="true">→</span></button></div>`;
  try{panel.open=localStorage.getItem('lesson-builder-hidden')!=='true';}catch{}
  const syncVisibility=()=>{q('#builder-toggle').textContent=panel.open?'Hide preparation ▴':'Show preparation ▾';try{localStorage.setItem('lesson-builder-hidden',String(!panel.open));}catch{}};
  panel.addEventListener('toggle',syncVisibility);
  q('.screen').before(panel);syncVisibility();
  q('#builder-progress').append(q('#preparation-progress'));
  const legacy=document.createElement('div');legacy.id='legacy-preparation';legacy.hidden=true;
  legacy.append(q('.prepare'),q('#quick-preparation'));document.body.append(legacy);
  q('#builder-next').onclick=next;
 }
 function connect(b){
  api=b;
  if(b.chatgptState)b.chatgptState(raw=>{account=JSON.parse(raw);render();});
  b.chatgptChanged?.connect(raw=>{
   account=JSON.parse(raw);
   if(pending&&account.connected){const request=pending;pending=null;execute(request.id,request.method);}
   else if(pending&&['error','disconnected'].includes(account.state)){const s=states.get(pending.id);if(s){s.waiting=false;s.step=2;s.error=account.message;}pending=null;}
   render();
  });
 }
 function branches(ep,s){
  const stored=(s.step===3?s.startedWithSaved:ep.cues?.length)&&s.method==='auto',english=ep.language==='en';
  const audioUsed=['download','model','asr'].includes(ep.preparationProgress?.stage)||/^Whisper /i.test(ep.captionSource||'');
  const trackUsed=!audioUsed&&!stored&&ep.cues?.length&&['translate','workbook'].includes(ep.preparationProgress?.stage);
  const items=[['auto',stored?'Saved subtitles':'Find subtitles',stored?'Reuse this episode’s saved transcript.':(english||ep.language==='zh'?'Check original YouTube caption tracks.':'Check subtitle websites, community tracks and YouTube.')],['import','Import subtitles','Choose a matching SRT / VTT file.'],['audio','Generate from audio','Choose a matching local video or audio file.']];
  return '<div class="builder-branches" aria-label="Subtitle route">'+items.map(([key,title,detail])=>'<div class="builder-branch '+(s.method===key?'chosen':'unchosen')+'"><strong>'+title+'</strong><small>'+detail+'</small>'+(key==='auto'&&!stored?'<div class="branch-fork"><span data-branch="captions" class="'+(trackUsed?'route-used':'')+'">Track found → use captions</span><span data-branch="asr" class="'+(audioUsed?'route-used':'')+'">No track → download audio → speech recognition</span></div>':'')+'</div>').join('')+'</div><div class="builder-merge">↓ '+(english?(ep.textbookUnit?'Plain English subtitles → keep the textbook unit':'Plain English subtitles → practise this video'):ep.language==='zh'?'Chinese subtitles → pinyin, English & word meanings → episode activities':'Armenian subtitles → English translation & word meanings → episode activities')+'</div>';
 }
 function render(){
  if(typeof current==='undefined'||!current||!q('#lesson-builder'))return;
  const ep=current,s=state(ep),english=ep.language==='en';
  const running=busy(ep),done=complete(ep),stage=ep.preparationProgress?.stage;
  if(running){s.step=3;s.waiting=false;}
  else if(done&&s.step===3){s.step=4;s.waiting=false;}
  else if(s.step===3&&!s.waiting&&['failed','cancelled','interrupted','needs-action','stale'].includes(ep.preparationState))s.step=2;
  const verified=ep.youtubeVerificationRequired||/sign in to confirm|cookies are no longer valid/i.test(ep.status||'');
  let active=s.step===0?0:s.step===1?1:s.step===2?2:s.step===4?3:['translate','workbook'].includes(stage)?2:1;
  q('#builder-count').textContent=running?'Preparing automatically':s.step===4?'Ready to learn':'Step '+(Math.min(s.step,2)+1)+' of 3';
  q('#builder-path').innerHTML=['Video','Subtitle route',english&&ep.textbookUnit?'Textbook unit':'Learning unit','Learn'].map((label,i)=>'<li class="'+(i===active?'active':i<active?'passed':'')+'"'+(i===active?' aria-current="step"':'')+'><span>'+(i+1)+'</span>'+label+'</li>').join('');
  let html='',hint='';
  if(s.step===0){
   html='<h3>Start with this video</h3><p class="builder-video-title">'+esc(ep.title)+'</p><p>'+esc(ep.localMedia?'Your attached local video':ep.sourceUrl||'https://www.youtube.com/watch?v='+ep.videoId)+'</p>';
   if(english&&ep.textbookUnit)html+='<p class="builder-notice">'+esc(ep.mediaKind==='custom'||ep.localMedia?'Use the episode that matches your textbook tasks.':'This Friends compilation is a sampler, not the full S3E2. Use a matching episode for the full textbook activities.')+'</p><label>Video source<select id="builder-source"><option value="current">Keep this video</option><option value="youtube">Use another YouTube video</option><option value="local">Attach my episode video</option><option value="book">Read the original textbook</option></select></label><label id="builder-url-label"'+(s.source==='youtube'?'':' hidden')+'>YouTube URL<input id="builder-url" type="url" placeholder="https://www.youtube.com/watch?v=…" value="'+esc(s.url)+'"></label>';
   hint='Next: choose how to obtain the subtitles.';
  }else if(s.step===1||s.step===2){
   html='<h3>'+(s.step===1?'Choose the subtitle route':verified?'YouTube verification is needed':'Ready to prepare')+'</h3><label>Subtitle source<select id="builder-method"><option value="auto">'+(ep.cues?.length?'Use saved subtitles':'Find subtitles automatically; generate from audio if missing')+'</option><option value="import">Import a subtitle file</option><option value="audio">Generate subtitles from a local recording</option></select></label>'+branches(ep,s);
   if(s.step===2){
    html+='<p class="builder-notice">'+(english?(ep.textbookUnit?'The existing textbook activities and your answers will be kept. No ChatGPT connection is needed.':'Prepare English captions and transcript-based practice. No ChatGPT connection is needed.'):manual()?esc(modelLabel())+' will use a guided copy and paste for each batch and the workbook.':missingKey()?'Set your '+esc(modelLabel())+' key in Settings to continue.':choice()!=='chatgpt'?esc(modelLabel())+' will receive the title and subtitles for automatic generation. API charges may apply.':account.connected?'Your connected ChatGPT account will create translations, word meanings and exercises.':'Next step opens official ChatGPT sign-in. Preparation continues after you connect your own account.')+'</p>';
    if(verified)html+='<p class="builder-notice">The automatic download needs a YouTube check. Next step opens the video in the app; return after verification to retry. You may also choose an imported file or local recording above.</p>';
    if(['failed','cancelled','interrupted','needs-action','stale'].includes(ep.preparationState))html+='<p class="builder-error">'+esc(ep.status||'Retry to resume saved progress.')+'</p>';
   }
   hint=s.step===1?'The highlighted branch shows the route you selected.':s.method==='import'?'Next: select the subtitle file.':s.method==='audio'?'Next: select the matching recording.':verified?'Next: complete YouTube verification.':!english&&manual()?'Next step starts guided preparation.':!english&&missingKey()?'Next step opens Settings.':'Next: prepare automatically and save each completed stage.';
  }else if(s.step===3){
   html='<h3>'+esc(s.waiting?'Waiting for your sign-in':'Preparing your lesson')+'</h3>'+branches(ep,s);
   if(s.waiting)html+='<label>Sign-in<select id="builder-running-action"><option value="continue">Waiting for sign-in to finish</option><option value="reopen">Reopen official sign-in</option><option value="cancel-login">Cancel sign-in for now</option></select></label>';
   else html+='<label>While preparation runs<select id="builder-running-action"><option value="continue">Continue preparing automatically</option><option value="stop">Stop and keep completed progress</option></select></label>';
   hint=s.waiting?'Finish sign-in on the official OpenAI page. You can also manage sign-in in Settings.':!english&&manual()?'Follow the prompt and reply window for each batch.':'No extra clicks are needed. The active branch and progress update automatically.';
  }else{
   html='<h3>Your '+(english&&ep.textbookUnit?'textbook unit':'lesson')+' is ready</h3><p>'+ep.cues.length+' timed subtitle lines'+(english?(ep.textbookUnit?' with the textbook activities.':' with transcript-based practice.'): ', English meanings and episode activities.')+'</p><p class="muted">Check automatically generated wording against the video as you learn.</p><label>What comes next?<select id="builder-ready-action"><option value="continue">Start learning</option><option value="again">Prepare this lesson again</option></select></label>';
   hint='Next: open the first learning activity below the player.';
  }
  if(s.error)html+='<p class="builder-error" role="alert">'+esc(s.error)+'</p>';
  // Keep input focus and selections stable during background progress updates.
  const body=q('#builder-body');const focused=body.contains(document.activeElement);
  const signature=[ep.id,s.step,s.method,s.source,choice(),missingKey(),account.connected,verified,stage,ep.captionSource,ep.status,ep.cues?.length,s.waiting,s.error].join('|');
  if(body.dataset.signature!==signature){body.innerHTML=html;body.dataset.signature=signature;}
  if(q('#builder-source')){q('#builder-source').value=s.source;q('#builder-source').onchange=e=>{s.source=e.target.value;s.error='';render();};q('#builder-url').oninput=e=>{s.url=e.target.value;};}
  if(q('#builder-method')){q('#builder-method').value=s.method;q('#builder-method').onchange=e=>{s.method=e.target.value;s.error='';render();};}
  for(const id of ['builder-running-action','builder-ready-action'])if(q('#'+id)){q('#'+id).value=s.choice;q('#'+id).onchange=e=>{s.choice=e.target.value;render();};}
  q('#builder-progress').hidden=s.step<2||s.waiting;
  q('#builder-hint').textContent=hint;
  q('#builder-next').disabled=(s.waiting&&s.choice==='continue')||(running&&s.choice!=='stop')||ep.preparationState==='cancelling';
 }
 function execute(id,method){
  const ep=library.episodes.find(e=>e.id===id);if(!ep)return;
  if(method==='auto'&&(ep.youtubeVerificationRequired||/sign in to confirm|cookies are no longer valid/i.test(ep.status||''))){api.verifyYouTube(id);return;}
  const s=state(ep);s.startedWithSaved=!!ep.cues?.length;s.step=3;s.waiting=false;s.choice='continue';s.error='';render();
  const methodName=method==='import'?'importSubtitles':method==='audio'?'transcribe':'downloadSubtitles';
  const args=method==='import'?[id,ep.language||'hy']:[id];
  api[methodName](...args,()=>{
   const updated=library.episodes.find(e=>e.id===id);
   if(updated&&!busy(updated)&&!complete(updated)){s.step=2;s.waiting=false;}
   render();
  });
 }
 function next(){
  const ep=current,s=state(ep);s.error='';
  if(s.waiting){if(s.choice==='reopen')api.connectChatGPT();else if(s.choice==='cancel-login'){pending=null;s.waiting=false;s.step=2;api.cancelChatGPTLogin();}s.choice='continue';render();return;}
  if(busy(ep)){if(s.choice==='stop'){api.cancelPreparation(ep.id);s.choice='continue';}return;}
  if(s.step===0){
   if(s.source==='book'){q('#view-textbook').click();return;}
   if(s.source==='youtube'){
    if(!/^https?:\/\/(?:www\.)?(?:youtube\.com|youtu\.be)\//i.test(s.url.trim())){s.error='Enter a YouTube video URL to continue.';render();return;}
    const old=ep.videoId;api.setEpisodeVideo(ep.id,s.url.trim(),()=>{if(current.id===ep.id&&current.videoId!==old){s.step=1;s.source='current';}else{s.error='The video was not changed. Check the URL, or keep the current video.';}render();});return;
   }
   if(s.source==='local'){const old=ep.localMedia;api.attachMedia(ep.id,()=>{if(current.id===ep.id&&current.localMedia!==old){s.step=1;s.source='current';}render();});return;}
   s.step=1;
  }else if(s.step===1)s.step=2;
  else if(s.step===2){
   if(ep.language!=='en'&&missingKey()){q('#chatgpt-account').click();return;}
   if(ep.language!=='en'&&choice()==='chatgpt'&&!account.connected&&api.connectChatGPT){pending={id:ep.id,method:s.method};s.step=3;s.waiting=true;s.choice='continue';api.connectChatGPT();}
   else {execute(ep.id,s.method);return;}
  }else if(s.step===4){
   if(s.choice==='again'){s.step=0;s.choice='continue';}
   else{q('#tabs [data-tab="before"]')?.click();q('.workbook')?.scrollIntoView?.({behavior:'smooth',block:'start'});q('#tabs [data-tab="before"]')?.focus({preventScroll:true});}
  }
  render();
 }
 return {install,connect,render};
})();
