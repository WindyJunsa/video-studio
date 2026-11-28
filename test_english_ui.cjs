const fs=require('fs'),assert=require('assert'),vm=require('vm'),{JSDOM}=require('./test_dom.cjs');
const seed=JSON.parse(fs.readFileSync(__dirname+'/seed.json','utf8'));
const english=JSON.parse(fs.readFileSync(__dirname+'/english-unit.json','utf8'));english.cues=[{start:0,end:3,hy:'A plain English test line <safe>.',en:''}];seed.episodes.push(english);
function launch(storage){
 const dom=new JSDOM(fs.readFileSync(__dirname+'/ui/index.html','utf8'),{url:'http://localhost:9999/',runScripts:'outside-only'}),w=dom.window;
 if(storage)Object.entries(storage).forEach(([k,v])=>w.localStorage.setItem(k,v));
 w.matchMedia=()=>({matches:false});w.HTMLElement.prototype.scrollTo=function(){};w.HTMLMediaElement.prototype.pause=()=>{};w.HTMLMediaElement.prototype.play=()=>Promise.resolve();w.qt={webChannelTransport:{}};
 let change,episodePatch;const saved=[];w.preparationRequests=[];
 w.QWebChannel=function(t,cb){cb({objects:{studio:{load:cb=>cb(JSON.stringify(seed)),changed:{connect(fn){change=fn}},episodeChanged:{connect(fn){episodePatch=fn}},selectLearningEpisode:id=>{const ep=seed.episodes.find(e=>e.id===id);if(ep){seed.learningView??={episodes:{}};seed.learningView.language=ep.language||'hy';seed.learningView.episodes[ep.language||'hy']=id;}},status:{connect(){}},answer:(...x)=>saved.push(x),downloadSubtitles:id=>w.preparationRequests.push(id)}}})};
 for(const f of ['dictionary','words','workbook','watch','preparation','english-unit','languages','chatgpt','lesson-builder','app'])vm.runInContext(fs.readFileSync(__dirname+'/ui/'+f+'.js','utf8'),dom.getInternalVMContext());
 return {dom,w,saved,change,episodePatch};
}
const {dom,w,saved,change,episodePatch}=launch(),q=s=>w.document.querySelector(s);
assert(q('.brand img').src.endsWith('logo-bold-v7.png'));
q('#language-switch').click();assert.equal(w.document.body.dataset.learningLanguage,'en');assert.equal(w.document.querySelectorAll('#episodes button').length,1);
assert(q('#legacy-preparation').hidden);assert(q('#lesson-builder'));q('#builder-next').click();q('#builder-next').click();q('#builder-next').click();assert.deepEqual(w.preparationRequests,[english.id]);
assert(!q('#add').hidden);assert(q('#dictionary-info').hidden);assert(q('#english').closest('label').hidden);assert.equal(w.document.querySelectorAll('.hy-word').length,0);
assert.equal(q('.lyric p').textContent,english.cues[0].hy);assert(q('.lyric-english').hidden);assert.equal(q('.lyric p').lang,'en');assert(!q('#activity').textContent.includes('AI draft'));
for(const tab of ['before','words','details','inference','order','dictation','shadow','grammar','rewrite']){
 q(`[data-tab="${tab}"]`).click();assert(q('#activity h2'),tab);
 const input=q('[data-answer]');assert(input,tab);input.value='English '+tab;input.dispatchEvent(new w.Event('input'));
 if(tab==='words')assert.equal(w.document.querySelectorAll('.phrase').length,19);
 if(tab==='dictation')assert(q('#lyrics-lines').textContent.includes('Listen first'));
}
q('[data-tab="details"]').click();const radio=q('[data-choice]');radio.checked=true;radio.dispatchEvent(new w.Event('change'));q('[data-check-choice]').click();assert(q('.feedback').textContent.includes('Matches'));
assert(saved.every(x=>x[0]===english.id));
// A background Armenian checkpoint must not change the selected mode or subtitle view.
const update=JSON.parse(w.eval('JSON.stringify(library)'));update.episodes[0].status='Background update';change(JSON.stringify(update));assert.equal(w.document.body.dataset.learningLanguage,'en');
const existingLine=q('.cue');const activeInput=q('[data-answer]');
episodePatch(JSON.stringify({id:english.id,changes:{status:'Status only'},removed:[]}));
assert.strictEqual(q('.cue'),existingLine);assert.strictEqual(q('[data-answer]'),activeInput);
episodePatch(JSON.stringify({id:seed.episodes[0].id,changes:{status:'Background preparation'},removed:[]}));
assert.strictEqual(q('.cue'),existingLine);
q('#language-switch').click();assert.equal(w.document.body.dataset.learningLanguage,'hy');assert(!q('#dictionary-info').hidden);assert(q('#english-media-tools').hidden);
q('#language-switch').click();q('[data-tab="rewrite"]').click();assert.equal(q('[data-answer]').value,'English rewrite');
const storage=Object.fromEntries(Object.keys(w.localStorage).map(k=>[k,w.localStorage.getItem(k)]));const next=launch(storage);assert.equal(next.w.document.body.dataset.learningLanguage,'en');
next.dom.window.close();
const newEnglish={id:'new-en',language:'en',title:'New English video',videoId:'v50Ac2XEBRA',cues:[{start:0,end:3,hy:'A new English line.',en:''}],answers:{},preparationState:'ready'};
const withNew=JSON.parse(w.eval('JSON.stringify(library)'));withNew.episodes.push(newEnglish);change(JSON.stringify(withNew));
assert.equal(q('#title').textContent,newEnglish.title);assert(!q('#add').hidden);assert(!q('#activity').textContent.includes('Armenian'));
assert(!q('#builder-body').textContent.includes('Friends'));assert(!q('#activity').textContent.includes('breezy'));
dom.window.close();console.log('PASS: logo switch, remembered mode, separate answers/watchlists, all nine textbook sections, plain English subtitles, quiz feedback and background updates.');
