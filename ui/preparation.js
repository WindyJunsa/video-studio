'use strict';
const PreparationView=(()=>{
 const q=s=>document.querySelector(s);
 const stages=['Find subtitles','Generate from audio if needed','Translate','Create unit'];
 function install(){
  const panel=document.createElement('section');panel.id='preparation-progress';panel.hidden=true;
  panel.innerHTML='<div class="prep-heading"><div><p class="eyebrow">AUTOMATIC PREPARATION</p><strong id="prep-label"></strong></div><strong id="prep-percent"></strong></div><progress id="prep-bar" max="100" aria-label="Current preparation stage"></progress><div class="prep-metrics"><span id="prep-detail"></span><span id="prep-eta"></span></div><div id="prep-stages"></div>';
  q('#status').after(panel);setInterval(()=>{if(typeof current!=='undefined'&&current)render();},1000);
 }
 function duration(seconds){if(seconds<60)return Math.max(1,Math.ceil(seconds))+' sec';if(seconds<3600)return Math.ceil(seconds/60)+' min';return Math.floor(seconds/3600)+' hr '+Math.ceil(seconds%3600/60)+' min';}
 function connect(bridge){
  if(bridge.preparationProgress?.connect)bridge.preparationProgress.connect(raw=>{const value=JSON.parse(raw),ep=library.episodes.find(e=>e.id===value.episodeId);if(ep){ep.preparationProgress=value.progress;if(ep===current){render();if(typeof LessonBuilder!=="undefined")LessonBuilder.render();}}});
 }
 function render(){
  if(typeof current==='undefined'||!current||!q('#preparation-progress'))return;
  let p=current.preparationProgress;const state=current.preparationState;
  if(!p&&['running','queued'].includes(state))p={state,label:state==='queued'?'Waiting for the previous episode':'Preparing this episode',percent:null};
  q('#preparation-progress').hidden=!p;if(!p)return;
  const status=['ready','failed','cancelled','interrupted','needs-action','cancelling'].includes(state)?state:p.state||state;
  const running=status==='running',finished=status==='ready';
  const labels={ready:'Subtitles and learning unit ready',failed:'Preparation stopped',cancelled:'Preparation cancelled',interrupted:'Preparation interrupted','needs-action':'Verification needed',cancelling:'Stopping preparation…',queued:'Waiting for the previous episode'};
  q('#prep-label').textContent=labels[status]||p.label||'Preparing this episode';
  const percent=finished?100:p.percent,known=typeof percent==='number'&&Number.isFinite(percent);
  q('#prep-percent').textContent=known?Math.round(percent)+'%':'';
  const bar=q('#prep-bar');if(known)bar.value=percent;else if(running||status==='queued')bar.removeAttribute('value');else bar.value=0;
  bar.setAttribute('aria-label',q('#prep-label').textContent);q('#preparation-progress').dataset.state=status;
  let detail='';if(p.total>0&&p.completed>=0){if(p.unit==='seconds')detail=time(p.completed)+' / '+time(p.total)+' audio processed';else if(p.unit==='bytes')detail=(p.completed/1048576).toFixed(1)+' / '+(p.total/1048576).toFixed(1)+' MB';else detail=p.completed+' / '+p.total+' '+(p.unit||'items');}
  q('#prep-detail').textContent=finished?(current.language==='zh'?'Simplified Chinese, pinyin, English and nine activities are ready.':current.language==='en'?'English captions and practice are ready.':'English subtitles, word meanings and activities are ready.'):detail||(['failed','needs-action','interrupted','cancelled'].includes(status)?current.status||'': 'Progress for the current stage');
  let eta='';if(running){const age=Math.max(0,Date.now()/1000-(p.updatedAt||Date.now()/1000));eta=typeof p.etaSeconds==='number'?(p.etaSeconds===0?'Finishing this stage…':age>=p.etaSeconds?'Updating estimate…':'About '+duration(p.etaSeconds-age)+' left in this stage'):'Estimating time remaining…';}
  if(status==='queued')eta='Starts when the previous episode finishes';if(status==='cancelling')eta='Waiting for the current operation to stop';
  q('#prep-eta').textContent=eta;
  const index={search:0,download:1,model:1,asr:1,translate:2,workbook:3}[p.stage];
  q('#prep-stages').innerHTML=(current.language==='en'?stages.slice(0,2):stages).map((label,i)=>'<span'+(i===index&&running?' class="active"':'')+'>'+label+'</span>').join('<span aria-hidden="true">›</span>');
 }
 return {install,connect,render};
})();
