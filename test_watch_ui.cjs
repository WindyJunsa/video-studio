const fs=require('fs'),assert=require('assert'),vm=require('vm'),{JSDOM}=require('./test_dom.cjs');
const dom=new JSDOM(fs.readFileSync(__dirname+'/ui/index.html','utf8'),{url:'http://127.0.0.1:9999/',runScripts:'outside-only'}),w=dom.window;
const data={episodes:[{id:'watch-fixture',title:'Synthetic watch test',videoId:'qrgWVmAlIRQ',answers:{},cues:Array.from({length:300},(_,i)=>({start:i*3,end:i*3+2,hy:i===1?'[երաժշտություն]':'Բարև '+i,en:'Hello '+i}))}]};
let timers=[],seeks=[],scrolls=0,options;
w.setTimeout=fn=>(timers.push(fn),timers.length);w.clearTimeout=()=>{};
w.matchMedia=()=>({matches:false});w.HTMLElement.prototype.scrollTo=function(){scrolls++;};w.HTMLMediaElement.prototype.pause=()=>{};
w.qt={webChannelTransport:{}};w.QWebChannel=function(t,cb){cb({objects:{studio:{load:cb=>cb(JSON.stringify(data)),changed:{connect(){}},status:{connect(){}},answer(){}}}})};
for(const file of ['dictionary','words','workbook','watch','preparation','english-unit','languages','chatgpt','lesson-builder','app'])vm.runInContext(fs.readFileSync(__dirname+'/ui/'+file+'.js','utf8'),dom.getInternalVMContext());
const run=code=>vm.runInContext(code,dom.getInternalVMContext());
w.fakePlayer={getCurrentTime:()=>7,getDuration:()=>900,getPlayerState:()=>1,seekTo:t=>seeks.push(t),playVideo(){},pauseVideo(){},destroy(){}};
run('player=window.fakePlayer');
assert.equal(run('WatchView.previousIndex(current.cues,7)'),0); // Skip music between spoken cues.
assert.equal(run('WatchView.previousIndex(current.cues,8.5)'),2); // Gap: return to the preceding speech.
assert.equal(run('WatchView.previousIndex(current.cues,0)'),0);
assert.equal(run('WatchView.previousIndex([],0)'),-1);
w.document.querySelector('#back').click();assert.equal(seeks.at(-1),0);
run('WatchView.update(170,510)');assert(w.document.querySelector('[data-lyric="170"].current'));assert(w.document.querySelectorAll('.lyric').length<=60);
const before=scrolls;w.document.querySelector('#lyrics-scroll').dispatchEvent(new w.Event('wheel'));run('WatchView.update(171,513)');assert.equal(scrolls,before);
w.document.querySelector('#follow-lyrics').click();assert(scrolls>before);
run('WatchView.update(299,897)');const last=w.document.querySelector('[data-lyric="299"]');run('WatchView.update(299,897.5)');assert.strictEqual(w.document.querySelector('[data-lyric="299"]'),last);
w.document.querySelector('#english').checked=false;run('WatchView.update(299,897)');assert([...w.document.querySelectorAll('.lyric-english')].every(el=>el.hidden));
run('tab="dictation";WatchView.update(299,897)');assert(!w.document.querySelector('.lyric'));assert(w.document.querySelector('#lyrics-lines').textContent.includes('Listen first'));
run('WatchView.wake()');timers.at(-1)();assert(w.document.querySelector('.video-pane').classList.contains('controls-idle'));
w.document.querySelector('.video-pane').dispatchEvent(new w.Event('pointermove'));assert(!w.document.querySelector('.video-pane').classList.contains('controls-idle'));
w.YT={Player:function(id,o){options=o;return w.fakePlayer;}};run('videoRequested=true;mountVideo()');assert.equal(options.playerVars.controls,0);
assert(w.document.querySelector('.video-pane #video-area'));assert(w.document.querySelector('.lyrics-panel #lyrics-scroll'));
dom.window.close();console.log('PASS: previous sentence, music/gaps, bounded lyrics, follow/resume, end stability, English/dictation visibility, idle controls and native progress hidden.');
