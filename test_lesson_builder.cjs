const fs=require('fs'),vm=require('vm'),assert=require('assert'),{JSDOM}=require('./test_dom.cjs');
function launch({language='hy',connected=true,verify=false}={}){
 const dom=new JSDOM(fs.readFileSync(__dirname+'/ui/index.html','utf8'),{url:'http://localhost/',runScripts:'outside-only'}),w=dom.window,ctx=dom.getInternalVMContext();
 w.matchMedia=()=>({matches:false});w.HTMLElement.prototype.scrollTo=function(){};w.HTMLElement.prototype.scrollIntoView=function(){};w.HTMLMediaElement.prototype.pause=()=>{};w.HTMLDialogElement.prototype.showModal=function(){this.open=true};w.HTMLDialogElement.prototype.close=function(){this.open=false};
 const ep={id:'fixture',title:'Fixture',videoId:'abcdefghijk',language,cues:[],answers:{},preparationState:'idle',youtubeVerificationRequired:verify};
 const events={changed:[],chatgptChanged:[],preparationProgress:[],chatgptRequired:[],status:[]},calls=[];
 const bridge={load:cb=>cb(JSON.stringify({episodes:[ep]})),chatgptState:cb=>cb(JSON.stringify({connected,state:connected?'connected':'disconnected'})),selectLearningEpisode(){},answer(){}};
 for(const name of Object.keys(events))bridge[name]={connect:fn=>events[name].push(fn)};
 for(const name of ['downloadSubtitles','importSubtitles','transcribe','connectChatGPT','cancelChatGPTLogin','cancelPreparation','verifyYouTube'])bridge[name]=(...args)=>{const cb=typeof args.at(-1)==='function'?args.pop():null;calls.push([name,...args]);if(name==='importSubtitles')cb?.();};
 w.qt={webChannelTransport:{}};w.QWebChannel=function(t,cb){cb({objects:{studio:bridge}})};
 for(const file of ['dictionary','words','workbook','watch','preparation','english-unit','languages','chatgpt','lesson-builder','app'])vm.runInContext(fs.readFileSync(__dirname+'/ui/'+file+'.js','utf8'),ctx);
 const q=s=>w.document.querySelector(s),next=()=>q('#builder-next').click(),run=s=>vm.runInContext(s,ctx);
 const choose=(id,value)=>{q(id).value=value;q(id).dispatchEvent(new w.Event('change'));};
 return {dom,w,ep,events,calls,q,next,run,choose};
}
{
 const t=launch();assert.equal(t.q('#lesson-builder').querySelectorAll('button').length,1);assert(t.q('#legacy-preparation').hidden);t.next();assert(t.q('.branch-fork').textContent.includes('No track'));t.next();assert.equal(t.calls.length,0);t.next();assert.equal(t.calls[0][0],'downloadSubtitles');
 t.run("current.preparationState='running';current.preparationProgress={stage:'asr',state:'running',percent:25};LessonBuilder.render()");assert(t.q('#builder-next').disabled);assert(t.q('[data-branch=asr]').classList.contains('route-used'));t.next();assert.equal(t.calls.length,1);
 t.choose('#builder-running-action','stop');assert(!t.q('#builder-next').disabled);t.next();assert.equal(t.calls.at(-1)[0],'cancelPreparation');
 t.run("current.preparationState='cancelled';current.status='Stopped';LessonBuilder.render()");assert(t.q('#builder-method'));t.dom.window.close();
}
{
 const t=launch();t.next();t.choose('#builder-method','import');assert(t.q('.builder-branch.chosen').textContent.includes('Import'));t.next();t.next();assert.deepEqual(t.calls,[['importSubtitles','fixture','hy']]);assert(t.q('#builder-method'));assert(!t.q('#builder-next').disabled);t.dom.window.close();
}
{
 const t=launch({connected:false});t.next();t.choose('#builder-method','audio');t.next();t.next();assert.deepEqual(t.calls,[['connectChatGPT']]);assert(t.q('#builder-next').disabled);
 for(const fn of t.events.chatgptChanged)fn(JSON.stringify({connected:true,state:'connected'}));assert.equal(t.calls.at(-1)[0],'transcribe');
 for(const fn of t.events.chatgptChanged)fn(JSON.stringify({connected:true,state:'connected'}));assert.equal(t.calls.filter(c=>c[0]==='transcribe').length,1);t.dom.window.close();
}
{
 const t=launch({connected:false});t.next();t.next();t.next();t.choose('#builder-running-action','cancel-login');t.next();assert.equal(t.calls.at(-1)[0],'cancelChatGPTLogin');
 for(const fn of t.events.chatgptChanged)fn(JSON.stringify({connected:true,state:'connected'}));assert(!t.calls.some(c=>c[0]==='downloadSubtitles'));t.dom.window.close();
}
{
 const t=launch({language:'en',connected:false});t.next();t.next();t.next();assert.deepEqual(t.calls,[['downloadSubtitles','fixture']]);assert(!t.q('#builder-body').textContent.includes('word meanings'));t.dom.window.close();
}
{
 const t=launch({verify:true});t.next();t.next();t.next();assert.deepEqual(t.calls,[['verifyYouTube','fixture']]);t.dom.window.close();
}
console.log('PASS: one-action lesson builder, branches, progress, stop/resume, imports, account handoff, cancellation, English and YouTube verification.');
