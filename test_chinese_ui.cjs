const fs=require('fs'),assert=require('assert'),vm=require('vm'),{JSDOM}=require('./test_dom.cjs');
const seed=JSON.parse(fs.readFileSync(__dirname+'/seed.json','utf8'));
const english=JSON.parse(fs.readFileSync(__dirname+'/english-unit.json','utf8'));english.cues=[{start:0,end:3,hy:'A plain English test line <safe>.',en:''}];seed.episodes.push(english);
seed.episodes.push({id:'zh-demo',language:'zh',title:'你好',videoId:'oaA5N6Wso_o',answers:{},cues:[{
 start:0,end:2,hy:'你好，你好！',en:'Hello!',words:[{surface:'你好',pinyin:'nǐ hǎo',meaning:'hello'},{surface:'你好',pinyin:'nǐ hǎo',meaning:'hello again'}]
}]});
let provider='chatgpt';
function launch(storage){
 const dom=new JSDOM(fs.readFileSync(__dirname+'/ui/index.html','utf8'),{url:'http://localhost:9999/',runScripts:'outside-only'}),w=dom.window;
 if(storage)Object.entries(storage).forEach(([k,v])=>w.localStorage.setItem(k,v));
 w.matchMedia=()=>({matches:false});w.HTMLElement.prototype.scrollTo=function(){};w.HTMLMediaElement.prototype.pause=()=>{};w.HTMLMediaElement.prototype.play=()=>Promise.resolve();w.qt={webChannelTransport:{}};
 let change,episodePatch;const saved=[];w.preparationRequests=[];
 w.QWebChannel=function(t,cb){cb({objects:{studio:{lessonProvider:cb=>cb(JSON.stringify({choice:provider,hasKey:false,model:'sample-model'})),setLessonProvider:(choice,cb)=>{provider=choice;cb(true);},connectChatGPT:()=>assert.fail('Unexpected ChatGPT login'),load:cb=>cb(JSON.stringify(seed)),changed:{connect(fn){change=fn}},episodeChanged:{connect(fn){episodePatch=fn}},selectLearningEpisode:id=>{const ep=seed.episodes.find(e=>e.id===id);if(ep){seed.learningView??={episodes:{}};seed.learningView.language=ep.language||'hy';seed.learningView.episodes[ep.language||'hy']=id;}},status:{connect(){}},answer:(...x)=>saved.push(x),downloadSubtitles:id=>w.preparationRequests.push(id)}}})};
 for(const f of ['dictionary','words','workbook','watch','preparation','english-unit','languages','chatgpt','lesson-builder','app'])vm.runInContext(fs.readFileSync(__dirname+'/ui/'+f+'.js','utf8'),dom.getInternalVMContext());
 return {dom,w,saved,change,episodePatch};
}
const {dom,w,saved,change,episodePatch}=launch(),q=s=>w.document.querySelector(s);
const cycle=()=>q('#language-switch').click(),step=()=>q('#builder-next').click();
cycle();cycle();
assert.equal(w.document.body.dataset.learningLanguage,'zh');
assert(q('#add').textContent.includes('Chinese'));
assert.equal(q('#lines [lang=zh]').textContent,'你好，你好！');
assert.equal(q('#builder-path').children.length,3);
assert(q('.builder-example').textContent.includes('Wǒmen'));
assert.equal(q('#lines .pinyin').textContent,'nǐ hǎo, nǐ hǎo!');
w.eval('WatchView.update(0,0,true)');
assert.equal(q('#lyrics-lines .pinyin').textContent,'nǐ hǎo, nǐ hǎo!');
assert.equal(q('#lyrics-lines .pinyin').nextElementSibling.textContent,'Hello!');
w.eval("tab='dictation';WatchView.update(0,0,true)");
assert(!q('#lyrics-lines .pinyin'));
w.eval("tab='before';WatchView.update(0,0,true)");
assert.equal(w.eval("LearningModes.pinyin({publisherPinyin:'Nǐ hǎo!',words:[{surface:'你好',pinyin:'nǐ hǎo'}]})"),'Nǐ hǎo!');
const words=q('#lines').querySelectorAll('.hy-word');
assert.equal(words.length,2);
words[1].focus();
assert(q('#word-tooltip').textContent.includes('hello again'));
assert(q('#word-tooltip').textContent.includes('nǐ hǎo'));
const select=q('#provider-choice');
for (const option of ['grok-api','gemini-api','claude-api','gemini','claude','grok']){
 select.value=option;select.onchange();
 assert.equal(q('#provider-credentials').hidden,!option.endsWith('-api'));
 assert(q('#settings-chatgpt').hidden);
}
step();assert(q('#builder-body').textContent.includes('Use saved subtitles'));
step();assert(q('.builder-review').textContent.includes('nine practice activities'));
assert(q('#builder-body').textContent.includes('Grok'));
assert(q('#builder-body').textContent.includes('Chinese subtitles'));
step();assert.deepEqual(w.preparationRequests,['zh-demo']);
const restored=launch();assert.equal(restored.w.document.body.dataset.learningLanguage,'zh');
restored.dom.window.close();
cycle();assert.equal(w.document.body.dataset.learningLanguage,'hy');
dom.window.close();console.log('PASS: Mandarin switching, repeated word hover, provider settings and guided lessons.');
