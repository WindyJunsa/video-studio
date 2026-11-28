const fs=require('fs'),assert=require('assert'),{JSDOM}=require('./test_dom.cjs');
const dom=new JSDOM(fs.readFileSync(__dirname+'/ui/index.html','utf8'),{url:'http://127.0.0.1:9999/',runScripts:'outside-only'}),w=dom.window;
const seed=JSON.parse(fs.readFileSync(__dirname+'/seed.json','utf8'));
// Explicit synthetic fixture, never shipped as a real video transcript.
seed.episodes[0].cues=[0,1,2,3].map(i=>({start:i*2,end:i*2+2,hy:'Փորձ '+i,en:'Test '+i}));let saved=[],change;
seed.episodes[0].cues[0].words=[{surface:'Փորձ',lemma:'փորձ',meaning:'context-specific test'}];
w.matchMedia=()=>({matches:false});w.HTMLElement.prototype.scrollTo=function(){};w.HTMLMediaElement.prototype.pause=()=>{};w.HTMLMediaElement.prototype.play=()=>Promise.resolve();w.qt={webChannelTransport:{}};
w.QWebChannel=function(t,cb){cb({objects:{studio:{load:cb=>cb(JSON.stringify(seed)),changed:{connect(fn){change=fn}},status:{connect(){}},answer:(...x)=>saved.push(x)}}})};
for(const file of ['dictionary','words','workbook','watch','preparation','english-unit','languages','lesson-builder','app'])require('vm').runInContext(fs.readFileSync(__dirname+'/ui/'+file+'.js','utf8'),dom.getInternalVMContext());
assert.equal(w.document.querySelectorAll('.cue').length,4);
for(const tab of ['before','words','details','inference','order','dictation','shadow','grammar','rewrite']){
 w.document.querySelector('[data-tab="'+tab+'"]').click();assert(w.document.querySelector('#activity h2'));
 const input=w.document.querySelector('[data-answer]');if(input){input.value='saved '+tab;input.dispatchEvent(new w.Event('input'));}
}
assert(saved.length>=8);assert.equal(w.document.querySelectorAll('#episodes button').length,seed.episodes.length);

const word=w.document.querySelector('.hy-word');word.dispatchEvent(new w.MouseEvent('pointerover',{bubbles:true}));
assert(w.document.querySelector('#word-tooltip').textContent.includes('context-specific test'));
const first=seed.episodes[0];first.workbookFingerprint='test-fingerprint';
first.workbook={summary:'This episode summary',prediction:'Predict something specific',culture:'This episode note',level:'A1',sourceNote:'Test fixture',words:[{hy:'Փորձ',en:'test',example:'Original example',cueIndex:0}],details:[{prompt:'Episode detail?',answer:'Episode answer',evidence:[1]}],inference:[{prompt:'Episode inference?',answer:'Maybe',evidence:[2]}],grammar:[{prompt:'Episode grammar?',answer:'Grammar answer',evidence:[0]}],sequence:[{event:'First',cueIndex:0},{event:'Second',cueIndex:1},{event:'Third',cueIndex:2}],dictation:[2],shadow:[3],rewrite:'Apply this specific episode'};
change(JSON.stringify(seed));
for(const tab of ['before','words','details','inference','order','dictation','shadow','grammar','rewrite']){w.document.querySelector('[data-tab="'+tab+'"]').click();assert(w.document.querySelector('#activity h2'));}
w.document.querySelector('[data-tab="details"]').click();assert(w.document.querySelector('#activity').textContent.includes('Episode detail?'));assert(w.document.querySelector('[data-listen="1"]'));assert(w.document.querySelector('[data-answer]').dataset.answer.startsWith('test-fingerp'));
assert(w.eval('ArmenianWords.lookup("գիրք",null).source').includes('Wiktionary'));
assert(w.eval('ArmenianWords.lookup("անհայտանհայտանհայտ",null).source').includes('Unknown'));
w.document.querySelector('[data-tab="order"]').click();let input=w.document.querySelector('[data-answer]');input.value='C B A';input.dispatchEvent(new w.Event('input'));w.document.querySelector('#check-order').click();assert(w.document.querySelector('#order-result').textContent.includes('Try again'));
input.value='A C B';input.dispatchEvent(new w.Event('input'));w.document.querySelector('#check-order').click();assert(w.document.querySelector('#order-result').textContent.startsWith('Correct'));
let playerLoads=0,playerDestroys=0;
w.YT={Player:function(){playerLoads++;this.destroy=()=>playerDestroys++;}};
w.eval('videoRequested=true;mountVideo()');w.onYouTubeSessionUpdated();
assert.equal(playerLoads,2);assert.equal(playerDestroys,1);assert(w.document.querySelector('#status').textContent.includes('reloaded'));
w.eval('videoRequested=false');w.onYouTubeSessionUpdated();assert.equal(playerLoads,2);assert(w.document.querySelector('#status').textContent.includes('Click Load video'));
dom.window.close();console.log('PASS: nine workbook activities, cue rendering and per-episode answer saving.');
