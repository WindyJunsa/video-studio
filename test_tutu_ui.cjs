const fs=require('fs'),assert=require('assert'),vm=require('vm'),{JSDOM}=require('./test_dom.cjs');
const data=JSON.parse(fs.readFileSync(__dirname+'/tutu-lessons.json','utf8'));
// Test only bundled cartoon lessons, with a simulated iframe clock.
data.learningView={language:'zh',episodes:{zh:'tutu-01'}};
const episode=data.episodes[0];assert.equal(episode.id,'tutu-01');assert.equal(episode.preparationState,'ready');
const dom=new JSDOM(fs.readFileSync(__dirname+'/ui/index.html','utf8'),{url:'http://127.0.0.1:9999/',pretendToBeVisual:true,runScripts:'outside-only'}),w=dom.window;
w.matchMedia=()=>({matches:false});w.HTMLElement.prototype.scrollTo=function(){};w.HTMLMediaElement.prototype.pause=()=>{};w.qt={webChannelTransport:{}};
w.QWebChannel=function(t,cb){cb({objects:{studio:{load:cb=>cb(JSON.stringify(data)),changed:{connect(){}},status:{connect(){}},answer(){}}}})};
for(const file of ['dictionary','words','workbook','watch','preparation','english-unit','languages','chatgpt','lesson-builder','app'])vm.runInContext(fs.readFileSync(__dirname+'/ui/'+file+'.js','utf8'),dom.getInternalVMContext());

let config,now=0,plays=0,pauses=0;
w.YT={Player:function(id,opts){config=opts;this.seekTo=t=>now=t;this.getCurrentTime=()=>now;this.playVideo=()=>plays++;this.pauseVideo=()=>pauses++;this.getPlayerState=()=>1;this.destroy=()=>{};}};
const q=s=>w.document.querySelector(s);
for(const ep of data.episodes){
 q('[data-episode="'+ep.id+'"]').click();
 assert(!q('#scene-guide').hidden);
 assert.equal(w.document.querySelectorAll('.cue .pinyin').length,6);
 assert.equal(w.document.querySelectorAll('#tabs button').length,9);
 for(const button of w.document.querySelectorAll('#tabs button')){
  button.click();assert(q('#activity h2'));assert(!q('#activity .draft-notice'));
 }
 q('#scene-guide button').click();
 assert.equal(config.playerVars.start,Math.floor(ep.scene.start));
 config.events.onReady();
 assert.equal(now,ep.scene.start);
 const before=pauses;now=ep.scene.end+0.1;
 w.eval('playbackTick();playbackTick()');
 assert.equal(pauses,before+1);
 q('[data-seek="2"]').click();assert.equal(now,ep.cues[2].start);
}
assert.equal(plays,6);
dom.window.close();console.log('PASS: all three Tutu lessons, nine activities each, pinyin, scene start, pause and cue replay.');
