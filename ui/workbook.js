// Render validated, episode-specific exercises. Model text is always escaped.
function generatedActivity(w,cues){
 if(current.language==='en'||!current.workbookFingerprint)return null;
 const evidence=indices=>`<div class="evidence">${indices.map(i=>`<button data-listen="${i}">▶ ${time(cues[i].start)}</button>`).join('')}</div>`;
 const questions=(key,title)=>`<h2>${title}</h2>`+w[key].map((q,i)=>field(`${key}-${i}`,q.prompt)+evidence(q.evidence)+`<details class="reveal"><summary>Compare with a suggested answer</summary><p>${esc(q.answer)}</p><small>${current.scene?'Check the cited lines and the video.':'AI interpretation: check the cited lines and the video.'}</small></details>`).join('');
 if(tab==='before')return '<p class="eyebrow">EPISODE UNIT · '+esc(w.level)+'</p><h2>Before you watch</h2><details class="reveal"><summary>Read the episode summary (contains spoilers)</summary><p>'+esc(w.summary)+'</p></details>'+field('prediction',w.prediction)+'<h3>Language & cultural context</h3><p>'+esc(w.culture)+'</p><p class="muted">'+esc(w.sourceNote)+'</p>';
 if(tab==='words')return '<h2>Language you can reuse</h2><p class="muted">Vocabulary anchored to this episode. Examples below are newly written practice sentences.</p>'+w.words.map((v,i)=>`<div class="phrase"><b lang="hy">${esc(v.hy)}</b> — ${esc(v.en)}${evidence([v.cueIndex])}<p lang="hy">${esc(v.example)}</p><small>${current.scene?'Original practice example':'Original practice example · AI draft'}</small>${field('word-'+i,'Make this expression useful in your own life.')}</div>`).join('');
 if(tab==='details')return questions('details','Catch the details');
 if(tab==='inference')return questions('inference','Read between the lines');
 if(tab==='grammar')return questions('grammar','Language detective');
 if(tab==='order'){
  const seq=w.sequence.map((s,i)=>({...s,original:i}));const shuffled=[...seq.slice(1),seq[0]].reverse();
  sequenceAnswer=shuffled.map((s,i)=>({index:s.cueIndex,label:String.fromCharCode(65+i)})).sort((a,b)=>a.index-b.index).map(s=>s.label).join('');
  return '<h2>Put the moments in order</h2><p>Use the letters to reconstruct the episode.</p>'+shuffled.map((s,i)=>`<p><b>${String.fromCharCode(65+i)}.</b> ${esc(s.event)}</p>`).join('')+field('sequence','Your order')+'<button id="check-order">Check order</button><p id="order-result" class="feedback"></p>';
 }
 if(tab==='dictation')return '<h2>Listen closely</h2><p>Listen before revealing the transcript. English subtitles are hidden when you replay a clip.</p>'+[...new Set(w.dictation)].map((i,n)=>evidence([i])+field('dictation-'+i,'Clip '+(n+1)+': write what you hear')+`<details class="reveal"><summary>Reveal source transcript</summary><p lang="hy">${LearningModes.markup(cues[i].hy,i)}</p>${LearningModes.pronunciation(cues[i])}<p>${esc(cues[i].en)}</p><small>Compare the wording with the recording.</small></details>`).join('');
 if(tab==='shadow')return '<h2>Read → record → mimic → compare</h2><p>Practise these selected lines. Record once, listen carefully, then record again.</p>'+w.shadow.map(i=>evidence([i])+`<p lang="hy">${LearningModes.markup(cues[i].hy,i)}</p>${LearningModes.pronunciation(cues[i])}<p>${esc(cues[i].en)}</p>`).join('')+'<div class="toolbar"><button id="record">● Record attempt</button><button id="stop-record" disabled>Stop</button></div><div id="recordings"></div><p class="muted">Download your recordings before leaving this activity.</p>'+field('pronunciation','Compare your stress, rhythm and connected speech. What improved?');
 if(tab==='rewrite')return '<h2>Make the language yours</h2>'+field('ending',w.rewrite)+field('next','Choose three expressions from this episode. When will you use them?');
 return null;
}
