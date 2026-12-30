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
 function state(ep){if(!states.has(ep.id))states.set(ep.id,{step:complete(ep)?4:['failed','interrupted','needs-action','cancelled'].includes(ep.preparationState)?2:0,method:'auto',source:'current',url:'',choice:'continue',waiting:false});return states.get(ep.id);}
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
 function sourceInfo(ep,s){
  const saved=s.step===3?s.startedWithSaved:ep.cues?.length;
  const language=ep.language==='zh'?'Chinese':ep.language==='en'?'English':'Armenian';
  const sources={
   auto:saved?['Use saved subtitles','Reuse the '+ep.cues.length+' lines on this device. No download is needed.']:
     ['Find subtitles automatically',language==='Armenian'?'Search subtitle sites, community tracks and YouTube.':'Check YouTube for '+language+' captions.'],
   import:['Import a subtitle file','Use an SRT, VTT or JSON file in '+language+' that matches the video.'],
   audio:['Transcribe a local recording','Choose a video or audio file. Speech recognition runs on this computer.']
  };
  return {saved,sources};
 }
 function sourcePicker(ep,s){
  const {saved,sources}=sourceInfo(ep,s);
  const options=Object.entries(sources).map(([id,[name]])=>'<option value="'+id+'">'+name+(id==='auto'?' (recommended)':'')+'</option>').join('');
  const [title,detail]=sources[s.method];
  const branch=s.method==='auto'&&!saved?'<div class="branch-fork"><span data-branch="captions"><b>Captions found</b> Use the timed text.</span><span data-branch="asr"><b>No track found</b> Download the audio and transcribe it locally.</span></div>':'';
  const note=(s.method==='audio'||branch)?'The first transcription downloads a speech model and may take several minutes.':s.method!=='auto'&&saved?'This will replace the saved subtitles for this video.':'';
  return '<label for="builder-method">Subtitle source</label><select id="builder-method">'+options+'</select><div class="builder-branch chosen"><strong>'+title+'</strong><small>'+detail+'</small>'+branch+(note?'<small>'+note+'</small>':'')+'</div>';
 }
 function output(ep){
  if(ep.language==='zh')return 'Simplified Chinese subtitles, tone-marked pinyin, English translations and nine practice activities.';
  if(ep.language==='en')return ep.textbookUnit?'English subtitles. Your textbook activities and answers stay saved.':'English subtitles and practice based on the transcript.';
  return 'Armenian subtitles, English translations, word meanings and nine practice activities.';
 }
 function progressText(ep,s){
  const stage=ep.preparationProgress?.stage;
  if(ep.preparationState==='queued')return 'Another video is being prepared first.';
  if(ep.preparationState==='cancelling')return 'Stopping after the current operation finishes.';
  if(stage==='workbook')return 'Building the nine activities from the translated transcript.';
  if(stage==='translate')return ep.language==='zh'?'Adding pinyin and English to the Simplified Chinese lines.':'Translating the transcript and explaining each word in context.';
  if(['download','asr','model'].includes(stage))return '<span class="route-used" data-branch="asr">'+(s.method==='auto'?'No usable subtitle track was found. ':'')+'Creating subtitles from the audio on this computer.</span>';
  return sourceInfo(ep,s).sources[s.method][1];
 }
 function nextAction(ep,s,verify){
  if(verify&&s.method==='auto')return 'Open YouTube verification in the app, then return to retry.';
  if(ep.language!=='en'&&missingKey())return 'Open Settings to enter your API key, then return here.';
  if(ep.language!=='en'&&choice()==='chatgpt'&&!account.connected)return 'Sign in to ChatGPT. Preparation will continue when you return.';
  if(s.method==='import')return 'Choose your subtitle file to begin.';
  if(s.method==='audio')return 'Choose your recording to begin.';
  return ep.language!=='en'&&manual()?'Start preparation and follow the copy and paste instructions.':'Start preparation. Completed steps are saved automatically.';
 }
 function render(){
  if(typeof current==='undefined'||!current||!q('#lesson-builder'))return;
  const ep=current,s=state(ep),english=ep.language==='en';
  const running=busy(ep),done=complete(ep),stage=ep.preparationProgress?.stage;
  const guide=q('#lesson-builder');
  guide.hidden=!!ep.scene&&done&&!running;
  if(running){s.step=3;s.waiting=false;}
  else if(done&&s.step===3){s.step=4;s.waiting=false;}
  else if(s.step===3&&!s.waiting&&['failed','cancelled','interrupted','needs-action','stale'].includes(ep.preparationState))s.step=2;
  const verified=ep.youtubeVerificationRequired||/sign in to confirm|cookies are no longer valid/i.test(ep.status||'');
  const active=Math.min(s.step,2),zh=ep.language==='zh';
  q('#builder-heading').textContent=s.step===4?'Ready to practise':s.step===3?(s.waiting?'Connect your account':'Preparing your video'):'Prepare this video';
  q('#builder-count').textContent=s.step===4?'Complete':s.step===3?(s.waiting?'Sign-in needed':'In progress'):'Step '+(active+1)+' of 3';
  q('#builder-path').hidden=s.step>=3;
  q('#builder-path').innerHTML=['Confirm video','Choose subtitles','Review & start'].map((label,i)=>'<li class="'+(i===active?'active':i<active?'passed':'')+'"'+(i===active?' aria-current="step"':'')+'><span>'+(i<active?'✓':i+1)+'</span>'+label+'</li>').join('');
  let html='',hint='';
  if(s.step===0){
   html='<div class="builder-intro"><div><h3>'+esc(ep.title)+'</h3><p>'+output(ep)+'</p></div>'+(zh?'<div class="builder-example"><small>Subtitle example</small><strong lang="zh">我们走吧。</strong><span lang="zh-Latn">Wǒmen zǒu ba.</span><span>Let’s go.</span></div>':'')+'</div>';
   if(english&&ep.textbookUnit)html+='<p class="builder-notice">'+esc(ep.mediaKind==='custom'||ep.localMedia?'Use the episode that matches your textbook tasks.':'This Friends compilation is a sampler, not the full S3E2. Use a matching episode for the full textbook activities.')+'</p><label>Video source<select id="builder-source"><option value="current">Keep this video</option><option value="youtube">Use another YouTube video</option><option value="local">Attach my episode video</option><option value="book">Read the original textbook</option></select></label><label id="builder-url-label"'+(s.source==='youtube'?'':' hidden')+'>YouTube URL<input id="builder-url" type="url" placeholder="https://www.youtube.com/watch?v=…" value="'+esc(s.url)+'"></label>';
   hint='Keep this video and choose how to get its subtitles.';
  }else if(s.step===1||s.step===2){
   if(s.step===1){
    html='<h3>Where should the subtitles come from?</h3>'+sourcePicker(ep,s);
    hint='Review your choices before anything starts.';
   }else{
    const source=sourceInfo(ep,s).sources[s.method];
    const provider=english?'No AI account needed.':manual()?esc(modelLabel())+' · Copy a prompt and paste the reply for each group of subtitles and the final workbook.':missingKey()?esc(modelLabel())+' · API key needed in Settings.':choice()!=='chatgpt'?esc(modelLabel())+' · Your provider receives the video title and transcript. API charges may apply.':account.connected?'ChatGPT · Connected. Your transcript will be sent to OpenAI.':'ChatGPT · Sign in with your account to continue.';
    html='<h3>'+esc(ep.title)+'</h3><dl class="builder-review"><dt>Subtitles</dt><dd>'+source[0]+'</dd><dt>Result</dt><dd>'+output(ep)+'</dd><dt>Account</dt><dd>'+provider+'</dd></dl><details class="builder-change"><summary>Change subtitle source</summary>'+sourcePicker(ep,s)+'</details>';
    if(verified&&s.method==='auto')html+='<p class="builder-notice">YouTube needs verification. You can also change the source to a subtitle file or local recording.</p>';
    if(['failed','cancelled','interrupted','needs-action','stale'].includes(ep.preparationState)&&!verified)html+='<p class="builder-error">'+esc(ep.status||'Retry to resume saved progress.')+'</p>';
    hint=nextAction(ep,s,verified);
   }
  }else if(s.step===3){
   html='<p>'+ (s.waiting?'Waiting for ChatGPT sign-in.':progressText(ep,s))+'</p>';
   if(s.waiting)html+='<label>Sign-in<select id="builder-running-action"><option value="continue">Waiting for sign-in to finish</option><option value="reopen">Reopen official sign-in</option><option value="cancel-login">Cancel sign-in for now</option></select></label>';
   else html+='<label>While preparation runs<select id="builder-running-action"><option value="continue">Continue preparing automatically</option><option value="stop">Stop and keep completed progress</option></select></label>';
   hint=s.waiting?'Finish sign-in on the official OpenAI page. You can also manage sign-in in Settings.':!english&&manual()?'Follow the prompt and reply window for each batch.':'No extra clicks are needed. The active branch and progress update automatically.';
  }else{
   html='<h3>Your '+(english&&ep.textbookUnit?'textbook unit':'lesson')+' is ready</h3><p>'+ep.cues.length+' timed subtitle lines'+(english?(ep.textbookUnit?' with the textbook activities.':' with transcript-based practice.'): zh?' with pinyin, English and nine practice activities.':', English meanings and episode activities.')+'</p><p class="muted">Check automatically generated wording against the video as you learn.</p><label>What comes next?<select id="builder-ready-action"><option value="continue">Start learning</option><option value="again">Prepare this lesson again</option></select></label>';
   if(ep.scene&&s.choice!=='again'){
    html='<p>All nine activities are ready. Play the scene below, then practise one line at a time.</p>';
    hint='Open the first activity below the player.';
   }else hint=s.choice==='again'?'Review your settings before preparing again.':'Open the first activity below the player.';
  }
  if(s.error)html+='<p class="builder-error" role="alert">'+esc(s.error)+'</p>';
  // Keep input focus and selections stable during background progress updates.
  const body=q('#builder-body');
  const signature=[ep.id,s.step,s.method,s.source,s.choice,choice(),missingKey(),account.connected,verified,stage,ep.captionSource,ep.status,ep.cues?.length,s.waiting,s.error].join('|');
  if(body.dataset.signature!==signature){body.innerHTML=html;body.dataset.signature=signature;}
  if(q('#builder-source')){q('#builder-source').value=s.source;q('#builder-source').onchange=e=>{s.source=e.target.value;s.error='';render();};q('#builder-url').oninput=e=>{s.url=e.target.value;};}
  if(q('#builder-method')){q('#builder-method').value=s.method;q('#builder-method').onchange=e=>{s.method=e.target.value;s.error='';render();};}
  for(const id of ['builder-running-action','builder-ready-action'])if(q('#'+id)){q('#'+id).value=s.choice;q('#'+id).onchange=e=>{s.choice=e.target.value;render();};}
  q('#builder-progress').hidden=s.step!==3||s.waiting;
  q('#builder-hint').textContent=s.choice==='stop'?'Stop preparation and keep completed steps.':hint;
  q('#builder-next').setAttribute('aria-describedby','builder-hint');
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
   if(s.method==='auto'&&(ep.youtubeVerificationRequired||/sign in to confirm|cookies are no longer valid/i.test(ep.status||''))){execute(ep.id,s.method);return;}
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
