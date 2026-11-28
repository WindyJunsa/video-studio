const fs=require('fs'),assert=require('assert'),vm=require('vm'),{JSDOM}=require('./test_dom.cjs');
const data=JSON.parse(fs.readFileSync(__dirname+'/starter-lessons.json','utf8'));
// Exercise Armenian rendering regardless of the user's remembered learning mode.
data.learningView={language:'hy',episodes:{hy:'banakum-s1e1'}};
const episode=data.episodes[0];assert.equal(episode.id,'banakum-s1e1');assert.equal(episode.preparationState,'ready');
const dom=new JSDOM(fs.readFileSync(__dirname+'/ui/index.html','utf8'),{url:'http://127.0.0.1:9999/',runScripts:'outside-only'}),w=dom.window;
w.matchMedia=()=>({matches:false});w.HTMLElement.prototype.scrollTo=function(){};w.HTMLMediaElement.prototype.pause=()=>{};w.qt={webChannelTransport:{}};
w.QWebChannel=function(t,cb){cb({objects:{studio:{load:cb=>cb(JSON.stringify(data)),changed:{connect(){}},status:{connect(){}},answer(){}}}})};
for(const file of ['dictionary','words','workbook','watch','preparation','english-unit','languages','chatgpt','lesson-builder','app'])vm.runInContext(fs.readFileSync(__dirname+'/ui/'+file+'.js','utf8'),dom.getInternalVMContext());
assert.equal(w.document.querySelectorAll('.cue').length,60);
assert(w.document.querySelector('#caption-source').textContent.includes('ASR'));
for(const tab of ['before','words','details','inference','order','dictation','shadow','grammar','rewrite']){
 w.document.querySelector('[data-tab="'+tab+'"]').click();assert(w.document.querySelector('#activity h2'));assert(!w.document.querySelector('.draft-notice'));
}
const word=w.document.querySelector('.hy-word');word.dispatchEvent(new w.MouseEvent('pointerover',{bubbles:true}));assert(!w.document.querySelector('#word-tooltip').hidden);
assert.equal(episode.cues.length,666);assert.equal(data.episodes.find(e=>e.id==='english-friends-unit-4').cues.length,359);
console.log('PASS: installed Banakum episode renders all nine generated activities, word hover, ASR provenance and bounded transcript.');dom.window.close();
