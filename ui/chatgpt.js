/* Account details are status only; credentials and OAuth URLs stay native. */
const ChatGPTView=(()=>{
 let bridge,dialog,button;
 function render(value){
  const section=dialog.querySelector('#settings-chatgpt');
  section.querySelector('.account-badge').textContent=value.connected?'Connected':value.state==='waiting'?'Awaiting sign-in':'Not connected';
  section.querySelector('.account-name').textContent=value.connected?[value.email,value.plan].filter(Boolean).join(' · '):'Your own ChatGPT account';
  section.querySelector('.account-message').textContent=value.message||'Connect to generate translations and learning units.';
  section.querySelector('[data-action="connect"]').hidden=!!value.connected;
  section.querySelector('[data-action="connect"]').disabled=value.state==='connecting';
  section.querySelector('[data-action="connect"]').textContent=value.state==='waiting'?'Reopen sign-in':'Connect ChatGPT';
  section.querySelector('[data-action="cancel"]').hidden=value.state!=='waiting';
  section.querySelector('[data-action="logout"]').hidden=!value.connected;
 }
 function show(account=false){
  if(!dialog.open)dialog.showModal();
  if(account)dialog.querySelector('#settings-chatgpt').scrollIntoView?.({block:'nearest'});
 }
 function close(){dialog?.close();}
 function connect(b){
  bridge=b;
  const sidebar=document.querySelector('aside'),scroll=document.createElement('div');scroll.className='sidebar-scroll';
  while(sidebar.firstChild)scroll.append(sidebar.firstChild);
  sidebar.append(scroll);
  const footer=document.createElement('div');footer.className='sidebar-footer';
  button=document.createElement('button');button.id='chatgpt-account';button.className='settings-button';
  button.setAttribute('aria-haspopup','dialog');button.setAttribute('aria-controls','chatgpt-dialog');
  button.innerHTML='<span aria-hidden="true">⚙</span> Settings';button.onclick=()=>show();footer.append(button);sidebar.append(footer);
  dialog=document.createElement('dialog');dialog.id='chatgpt-dialog';dialog.className='settings-dialog';dialog.setAttribute('aria-labelledby','settings-title');
  dialog.innerHTML=`<div class="settings-heading"><div><h2 id="settings-title">Settings</h2><p>Accounts & connection</p></div><button data-action="close" aria-label="Close settings">✕</button></div>
  <section class="settings-card" id="settings-youtube"><h3>YouTube</h3><p>Sign in to play videos and retrieve subtitles using your saved YouTube session.</p><div class="youtube-actions toolbar"></div><small>Your YouTube sign-in is saved separately from ChatGPT.</small></section>
  <section class="settings-card" id="settings-provider">
  <h3>Lesson generator</h3>
  <label for="provider-choice">Armenian & Chinese lessons</label>
  <select id="provider-choice">
   <option value="chatgpt">ChatGPT · connected account</option>
   <optgroup label="Personal account · copy and paste">
    <option value="gemini">Gemini · personal</option><option value="grok">Grok · personal</option><option value="claude">Claude · personal</option>
   </optgroup>
   <optgroup label="Automatic · your API key">
    <option value="gemini-api">Gemini API</option><option value="grok-api">Grok API</option><option value="claude-api">Claude API</option>
   </optgroup>
  </select>
  <p id="provider-help" role="status"></p>
  <div id="provider-credentials" hidden><button id="provider-key">Set model and API key</button> <button id="provider-clear">Forget key</button></div>
  <small>English videos use plain captions and do not require a model.</small></section>
  <section class="settings-card" id="settings-chatgpt"><div class="settings-section-heading"><h3>ChatGPT</h3><span class="account-badge"></span></div><p class="account-name"></p><p class="account-message" role="status"></p><div class="toolbar"><button data-action="connect">Connect ChatGPT</button><button data-action="refresh">Check connection</button><button data-action="cancel" hidden>Cancel sign-in</button><button data-action="logout" hidden>Sign out</button></div><small>Use your own account and its Codex allowance. No API key or separate installation is needed. Sign-in opens on OpenAI’s official website and is saved securely by your operating system.</small><details><summary>What is shared?</summary><p>Subtitle text is sent to OpenAI to generate translations and exercises. Speech recognition runs locally.</p></details></section>
  <section class="settings-card" id="settings-proxy"><h3>Proxy & network</h3><p>Configure the local HTTP proxy used by video playback, subtitle downloads, ChatGPT and lesson APIs.</p><button data-action="proxy">Change proxy settings</button><small>Leave the address blank for a direct connection. Restart the app after changing it.</small></section>`;
  document.body.append(dialog);
  const select=dialog.querySelector('#provider-choice'),help=dialog.querySelector('#provider-help');
  function syncProvider(ok=true){
   if(!bridge.lessonProvider)return;
   bridge.lessonProvider(raw=>{
    const {choice,model,hasKey}=JSON.parse(raw),auto=choice.endsWith('-api'),chat=choice==='chatgpt';
    select.value=choice;select.dataset.key=hasKey?'yes':'no';select.disabled=false;
    dialog.querySelector('#settings-chatgpt').hidden=!chat;
    dialog.querySelector('#provider-credentials').hidden=!auto;
    dialog.querySelector('#provider-clear').hidden=!hasKey;
    help.textContent=chat?'Sign in below to generate lessons automatically.':auto?
     model+' · '+(hasKey?'Key set for this session.':'Key needed for this session.')+' The provider receives subtitle text and the video title. API usage may cost money. Keys are cleared on exit.':
     'Copy the prompt into your own chat, then paste the JSON reply into Video Studio. Repeat for each subtitle batch and the workbook.';
    if(!ok)help.textContent='No change made. Finish active jobs or sign-in before changing settings. '+help.textContent;
    if(typeof LessonBuilder!=='undefined')LessonBuilder.render();
   });
  }
  select.onchange=()=>{select.disabled=true;bridge.setLessonProvider(select.value,syncProvider);};
  dialog.querySelector('#provider-key').onclick=()=>bridge.configureLessonKey(()=>syncProvider());
  dialog.querySelector('#provider-clear').onclick=()=>bridge.forgetLessonKey(syncProvider);
  syncProvider();
  let pressedOutside=false;
  function outside(event){
   const rect=dialog.getBoundingClientRect();
   return event.target===dialog&&(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom);
  }
  dialog.addEventListener('pointerdown',event=>{pressedOutside=outside(event);});
  dialog.addEventListener('pointercancel',()=>{pressedOutside=false;});
  dialog.addEventListener('click',event=>{if(pressedOutside&&outside(event))close();pressedOutside=false;});
  const youtube=document.querySelector('#youtube-login');youtube.textContent='YouTube sign-in · saved session';dialog.querySelector('.youtube-actions').append(youtube);
  const actions={connect:()=>bridge.connectChatGPT(),refresh:()=>bridge.refreshChatGPT(),cancel:()=>bridge.cancelChatGPTLogin(),logout:()=>bridge.disconnectChatGPT(),proxy:()=>{close();bridge.configureProxy();},close};
  dialog.querySelectorAll('[data-action]').forEach(el=>el.onclick=actions[el.dataset.action]);
  if(b.chatgptState){
   b.chatgptChanged.connect(s=>render(JSON.parse(s)));b.chatgptRequired.connect(()=>show(true));
   b.chatgptState(s=>render(JSON.parse(s)));
  }else render({connected:false});
 }
 return {connect,close};
})();
