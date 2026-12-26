'use strict';
// The watch view uses the public player API; it never modifies YouTube's iframe.
const WatchView=(()=>{
 let episodeId='',windowStart=-1,windowEnd=-1,lastLine=-2,lastMode='',follow=true,idleTimer,dragging=false;
 const q=s=>document.querySelector(s);
 function install(){
  const screen=q('.screen'),area=q('#video-area'),controls=q('.controls');
  screen.classList.add('watch-layout');
  const video=document.createElement('div');video.className='video-pane';screen.prepend(video);video.append(area);
  const transport=document.createElement('div');transport.className='transport';video.append(transport);
  transport.innerHTML='<div class="seek-row"><input id="video-progress" type="range" min="0" max="1" step="0.1" value="0" aria-label="Video position"><span id="duration">00:00</span></div>';
  transport.append(controls);q('.seek-row').insertBefore(q('#clock'),q('#duration'));
  q('#back').textContent='‹ Previous sentence';q('#replay').textContent='Replay';
  const play=document.createElement('button');play.id='play-pause';play.textContent='▶ Play';controls.insertBefore(play,q('#replay'));
  const mute=document.createElement('button');mute.id='mute';mute.textContent='Sound on';controls.append(mute);
  const expand=document.createElement('button');expand.id='expand-watch';expand.textContent='⛶';expand.setAttribute('aria-label','Expand video and subtitles');controls.append(expand);
  const lyrics=document.createElement('section');lyrics.className='lyrics-panel';lyrics.setAttribute('aria-label','Synchronized bilingual subtitles');
  lyrics.innerHTML='<div class="lyrics-heading"><div><span class="eyebrow">READ ALONG</span><h2>Subtitles</h2></div><button id="follow-lyrics" aria-pressed="true">Following</button></div><div id="lyrics-scroll" tabindex="0" aria-label="Scrolling subtitles"><div id="lyrics-lines"></div></div><p class="lyrics-tip">Click a time to replay · hover a word for English</p>';
  screen.append(lyrics);q('.captions').classList.add('legacy-caption');
  if(window.ResizeObserver)new ResizeObserver(()=>{const padding=Math.max(24,q('#lyrics-scroll').clientHeight/2-45)+'px';if(q('#lyrics-lines').style.paddingBlock!==padding)q('#lyrics-lines').style.paddingBlock=padding;if(follow)center(lastLine,true);}).observe(q('#lyrics-scroll'));
  q('#follow-lyrics').onclick=()=>{follow=!follow;followLabel();if(follow)center(lastLine,true);};
  for(const event of ['wheel','touchstart'])q('#lyrics-scroll').addEventListener(event,()=>{follow=false;followLabel();},{passive:true});
  play.onclick=()=>{if(current?.localMedia){const v=q('#local');v.paused?v.play().catch(()=>{}):v.pause();}else if(!player)q('#load-video').click();else player.getPlayerState?.()===1?player.pauseVideo?.():player.playVideo?.();wake();};
  mute.onclick=()=>{if(current?.localMedia)q('#local').muted=!q('#local').muted;else if(player)player.isMuted?.()?player.unMute?.():player.mute?.();wake();};
  expand.onclick=()=>{if(document.fullscreenElement)document.exitFullscreen?.();else screen.requestFullscreen?.().catch(()=>message('Full-screen view is unavailable.'));};
  q('#video-progress').oninput=()=>{dragging=true;q('#clock').textContent=time(+q('#video-progress').value);wake();};
  q('#video-progress').onchange=()=>{seek(+q('#video-progress').value);dragging=false;wake();};
  q('#video-progress').addEventListener('blur',()=>{dragging=false;});
  video.addEventListener('pointerenter',wake);video.addEventListener('pointermove',wake);
  transport.addEventListener('focusin',wake);transport.addEventListener('focusout',wake);
  q('#local').controls=false;
 }
 function followLabel(){q('#follow-lyrics').textContent=follow?'Following':'Resume follow';q('#follow-lyrics').setAttribute('aria-pressed',String(follow));}
 function playing(){return current?.localMedia?!q('#local').paused:player?.getPlayerState?.()===1;}
 function wake(){q('.video-pane')?.classList.remove('controls-idle');clearTimeout(idleTimer);idleTimer=setTimeout(()=>{if(playing()&&!dragging&&!q('.transport').querySelector(':focus-visible'))q('.video-pane').classList.add('controls-idle');},2600);}
 function reset(renderNow=true){episodeId=current.id;windowStart=-1;lastLine=-2;follow=true;followLabel();wake();if(renderNow)update(-1,0,true);}
 function indexAt(cues,t){for(let i=cues.length-1;i>=0;i--)if(cues[i].start<=t&&t<cues[i].end)return i;return -1;}
 function previousIndex(cues,t){
  if(!cues.length)return -1;
  const currentIndex=indexAt(cues,t);let i=currentIndex>=0?currentIndex-1:cues.findLastIndex(c=>c.start<t);
  const spoken=c=>/\p{L}/u.test(c.hy.replace(/\[[^\]]*\]/g,''));
  for(;i>=0;i--)if(spoken(cues[i]))return i;
  return cues.findIndex(spoken);
 }
 function center(i,instant=false){
  const row=q('#lyrics-lines').querySelector(`[data-lyric="${i}"]`),scroller=q('#lyrics-scroll');
  if(!row)return;
  const top=row.getBoundingClientRect().top-scroller.getBoundingClientRect().top+scroller.scrollTop-scroller.clientHeight/2+row.offsetHeight/2;
  if(scroller.scrollTo)scroller.scrollTo({top:Math.max(0,top),behavior:instant||matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
  else scroller.scrollTop=Math.max(0,top);
 }
 function update(i,t,force=false){
  if(!current||!q('#lyrics-lines'))return;
  const english=!LearningModes.isEnglish()&&q('#english').checked,masked=tab==='dictation',mode=masked+'|'+english;
  if(episodeId!==current.id){reset();return;}
  const reference=i>=0?i:Math.max(0,current.cues.findLastIndex(c=>c.start<=t));
  const rebuild=force||mode!==lastMode||windowStart<0||reference<windowStart||(windowEnd<current.cues.length&&reference>=windowEnd-3);
  if(rebuild){
   windowStart=Math.max(0,reference-15);windowEnd=Math.min(current.cues.length,windowStart+60);lastMode=mode;
   q('#lyrics-lines').innerHTML=masked?'<p class="lyrics-empty">Listen first. Reveal the transcript in the exercise below.</p>':current.cues.length?current.cues.slice(windowStart,windowEnd).map((c,n)=>{
    const j=windowStart+n;return `<article class="lyric" data-lyric="${j}"><button class="lyric-time" data-lyric-seek="${j}" aria-label="Replay subtitle at ${time(c.start)}">${time(c.start)}</button><p lang="${current.language||'hy'}">${LearningModes.markup(c.hy,j)}</p>${current.language==='zh'?LearningModes.pronunciation(c):''}<p class="lyric-english"${english?'':' hidden'}>${esc(c.en||'Translation not prepared')}</p></article>`;
   }).join(''):'<p class="lyrics-empty">Prepare this episode to show its timed subtitles here.</p>';
   q('#lyrics-lines').querySelectorAll('[data-lyric-seek]').forEach(b=>b.onclick=()=>{follow=true;followLabel();seekCue(+b.dataset.lyricSeek);});
  }
  if(i!==lastLine||rebuild){
   q('#lyrics-lines').querySelectorAll('.lyric').forEach(row=>{const n=+row.dataset.lyric;row.classList.toggle('current',n===i);row.classList.toggle('past',n<i);if(n===i)row.setAttribute('aria-current','true');else row.removeAttribute('aria-current');});
   if(follow&&!masked)center(i,rebuild);lastLine=i;
  }
  const duration=current.localMedia?q('#local').duration:player?.getDuration?.();
  const valid=Number.isFinite(duration)&&duration>0,range=q('#video-progress');range.disabled=!valid;
  if(valid){range.max=duration;if(!dragging)range.value=t;}q('#duration').textContent=valid?time(duration):'--:--';
  q('#play-pause').textContent=playing()?'Ⅱ Pause':'▶ Play';
  const muted=current.localMedia?q('#local').muted:player?.isMuted?.();q('#mute').textContent=muted?'Sound off':'Sound on';q('#mute').setAttribute('aria-pressed',String(!!muted));
  if(!playing())q('.video-pane').classList.remove('controls-idle');
 }
 function invalidate(){windowStart=-1;}
 return {install,reset,update,indexAt,previousIndex,wake,invalidate};
})();
