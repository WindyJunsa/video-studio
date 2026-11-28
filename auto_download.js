// Normal public-page controls only: no hidden APIs, authentication or verification handling.
// Called by the app with {url,submitted,wanted:['hy','en'],downloaded:[]}.
function subtitleAutomationStep(config){
 const visible=e=>!!(e&&e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden'&&getComputedStyle(e).display!=='none');
 const text=e=>(e?.innerText||e?.textContent||'').replace(/\s+/g,' ').trim();
 const body=document.body?.innerText||'';
 if(location.href==='about:blank'||!location.hostname)return {state:'loading'};
 if(!/^(?:www\.|app\.)?(?:downsub\.com|savesubs\.com)$/.test(location.hostname))return {state:'unsupported_page'};
 const challenge=/verify (?:that )?you are human|confirm you.re not a bot|security verification|access denied|验证您是人类|人机验证|安全验证|请完成验证/i.test(body)||[...document.querySelectorAll('iframe')].some(e=>visible(e)&&/recaptcha.*(?:anchor|bframe)|hcaptcha|challenges.cloudflare/i.test(e.src));
 if(challenge||[...document.querySelectorAll('input[type=password]')].some(visible))return {state:'needs_action',message:'The website requires verification or sign-in. Complete it personally in this window, then retry.'};
 if(/no (?:subtitles|captions) (?:found|available)|does not have (?:subtitles|captions)|没有(?:找到|可用).*字幕|找不到.*字幕/i.test(body))return {state:'no_captions'};
 if(!config.submitted){
  const field=[...document.querySelectorAll('input')].find(e=>visible(e)&&!e.disabled&&(e.name==='url'||e.type==='url'||/url|link|链接|网址/i.test(e.placeholder)));
  const buttons=[...document.querySelectorAll('button,input[type=submit]')].filter(visible);
  const button=buttons.find(e=>/^(?:file_download|download|download subtitles|get subtitles|extract|下载|提取)$/i.test(text(e)||e.value));
  if(!field||!button)return {state:'loading'};
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(field,config.url);
  field.dispatchEvent(new Event('input',{bubbles:true}));field.dispatchEvent(new Event('change',{bubbles:true}));
  if(button.disabled)return {state:'loading'};
  button.click();return {state:'submitted'};
 }
 const language=s=>/armenian|հայերեն|亚美尼亚语|亞美尼亞語|армянский/i.test(s)?'hy':/\benglish\b|英语|英語|английский/i.test(s)?'en':null;
 const translated=s=>/auto.?translat|translated|translation|自动翻译|自動翻譯|翻译成|перевод/i.test(s);
 const candidates=[];
 for(const control of document.querySelectorAll('button,a')){
  if(!visible(control)||control.disabled)continue;
  if(!/^(?:file_download\s*|download\s*)?(SRT|VTT)$/i.test(text(control)))continue;
  // DownSub labels each format control directly. Its parent also contains the
  // later translation panel, so an ancestor's text is not a safe track label.
  const directLabel=[control.getAttribute('data-title'),control.getAttribute('aria-label')].filter(Boolean).join(' ');
  const directLanguage=language(directLabel);
  if(directLanguage){
   const range=document.createRange();range.selectNodeContents(document.body);range.setEndBefore(control);
   const before=range.cloneContents().textContent||'';
   if(!translated(directLabel)&&!translated(before))candidates.push({control,lang:directLanguage,label:directLabel});
   continue;
  }
  let row=control.parentElement;
  for(let depth=0;row&&depth<5;depth++,row=row.parentElement){
   const label=text(row);if(label.length>700)break;
   const lang=language(label);if(!lang)continue;
   if(translated(label))break;
   // Translation sections often have a heading outside the individual language row.
   const before=body.slice(0,body.indexOf(label));
   if(/auto.?translat|自动翻译|自動翻譯/i.test(before))break;
   candidates.push({control,lang,label});break;
  }
 }
 for(const lang of config.wanted){
  if(config.downloaded.includes(lang))continue;
  const candidate=candidates.find(x=>x.lang===lang);
  if(candidate){
   if(config.downloadLanguage===lang){candidate.control.click();return {state:'downloading',language:lang,label:candidate.label};}
   return {state:'ready_download',language:lang,label:candidate.label};
  }
 }
 if(candidates.length&&config.downloaded.length)return {state:'finished',available:[...new Set(candidates.map(x=>x.lang))]};
 const formats=[...document.querySelectorAll('button,a')].filter(e=>visible(e)&&/^(?:file_download\s*)?(SRT|VTT)$/i.test(text(e)));
 if(formats.length)return {state:'no_matching_track',message:'No unambiguously original Armenian/English subtitle track found.',labels:formats.slice(0,8).map(e=>text(e.parentElement.parentElement).slice(0,500))};
 return {state:'waiting'};
}
