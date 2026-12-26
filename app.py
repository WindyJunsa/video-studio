import sys,json,threading,functools,shutil,uuid,mimetypes,os
import time
_BOOT_TIME=time.perf_counter()
if sys.platform=='win32' and os.environ.get('VIDEO_STUDIO_SOFTWARE_RENDERING')=='1':
    os.environ.setdefault('QTWEBENGINE_CHROMIUM_FLAGS','--disable-gpu')
    os.environ.setdefault('QT_QUICK_BACKEND','software')
    os.environ.setdefault('QT_OPENGL','software')
from pathlib import Path
from studio_paths import ROOT,DATA,default_proxy
if sys.platform=='win32':sys.path.insert(0,str(ROOT.parent/'.video-desktop-runtime'))
from core import parse_captions,align_english,save_json,video_id
from pipeline import prepare,transcribe_audio,simplified,simplify_cues,normalize_chinese_episode
from preparation_progress import PREFIX,ProgressTracker
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from PySide6.QtCore import QObject,Slot,Signal,QUrl,QThread,QTimer,QLockFile
from PySide6.QtWidgets import QApplication,QMainWindow,QFileDialog,QMessageBox,QInputDialog
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEnginePage,QWebEnginePermission,QWebEngineSettings,QWebEngineProfile
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtNetwork import QNetworkProxy,QLocalServer,QLocalSocket
from PySide6.QtGui import QDesktopServices,QIcon
from english import install_unit,prepare_english
from library_updates import update_watchlist
from starter_content import install_starters
from chatgpt_connection import ChatGPTConnection
from providers import CHOICES, NAMES, MODELS, Provider, manual_dialog
LANG_NAMES={'hy':'Armenian','en':'English','zh':'Chinese'}

class ManualRequests(QObject):
    requested=Signal(object)
    def __init__(self,window):
        super().__init__()
        self.window=window
        self.requested.connect(self.show)
    @Slot(object)
    def show(self,request):
        manual_dialog(self.window,request)
    def ask(self,name,prompt,schema,cancel):
        done=threading.Event()
        request={'args':(name,prompt,schema,cancel,done)}
        self.requested.emit(request)
        while not done.wait(.2):
            if cancel.is_set():raise RuntimeError('Cancelled.')
        if 'result' not in request:raise RuntimeError('Cancelled. Saved completed batches.')
        return request['result']

STATE=DATA/'library.json'
CONFIG=DATA/'settings.json'
def proxy_address():
    return json.loads(CONFIG.read_text(encoding='utf-8')).get('proxy',default_proxy()) if CONFIG.exists() else default_proxy()

def route_browser_popup(request,youtube_session):
    if youtube_session.open_request(request):return
    if request.isUserInitiated() and request.requestedUrl().scheme()=='https':QDesktopServices.openUrl(request.requestedUrl())

class Worker(QThread):
    done=Signal(str);failed=Signal(str);progress=Signal(str);checkpoint=Signal(str)
    def __init__(self,fn):super().__init__();self.fn=fn;self.cancel=threading.Event()
    def run(self):
        try:self.done.emit(json.dumps(self.fn(self.progress.emit,lambda value:self.checkpoint.emit(json.dumps(value,ensure_ascii=False)),self.cancel),ensure_ascii=False))
        except Exception as e:self.failed.emit(str(e))

class Bridge(QObject):
    changed=Signal(str);episodeChanged=Signal(str);status=Signal(str);preparationProgress=Signal(str)
    chatgptChanged=Signal(str);chatgptRequired=Signal()
    def __init__(self,window,read_only=False):
        super().__init__();self.window=window;self.read_only=read_only;self.jobs=[];self.queue=[];self.running_id=None;self.download_windows=[]
        self.pending_chatgpt=[]
        self.manual=ManualRequests(window)
        self.keys={}
        config=json.loads(CONFIG.read_text(encoding='utf-8')) if CONFIG.exists() else {}
        self.provider=config.get('lessonProvider','chatgpt')
        if self.provider not in CHOICES:self.provider='chatgpt'
        self.models=config.get('lessonModels',{})
        self.account=getattr(window,'chatgpt',None)
        if self.account:
            self.account.changed.connect(self.chatgptChanged.emit)
            self.account.connected.connect(self.resumeChatGPT)
        self.save_timer=QTimer(self);self.save_timer.setSingleShot(True);self.save_timer.timeout.connect(self.flush)
        self.progress_save_timer=QTimer(self);self.progress_save_timer.setSingleShot(True);self.progress_save_timer.timeout.connect(self.flush)
        self.data=json.loads((STATE if STATE.exists() else ROOT/'seed.json').read_text(encoding='utf-8'))
        install_unit(self.data)
        update_watchlist(self.data)
        install_starters(self.data)
        for episode in self.data['episodes']:normalize_chinese_episode(episode)
        self._published={ep['id']:self._fields(ep) for ep in self.data['episodes']}
        for ep in self.data['episodes']:
            if ep.get('preparationState') in ('running','queued'):
                ep.update(preparationState='interrupted',status='Preparation interrupted. Retry to resume saved captions and completed batches.')
                ep['preparationProgress']={**ep.get('preparationProgress',{}),'state':'interrupted','etaSeconds':None}
    @staticmethod
    def _fields(ep):return {key:json.dumps(value,ensure_ascii=False,separators=(',',':')) for key,value in ep.items()}
    def commit(self,id=None):
        self.progress_save_timer.stop()
        if not self.read_only:self.save_timer.start(350)
        if id is None:
            self._published={ep['id']:self._fields(ep) for ep in self.data['episodes']}
            self.changed.emit(json.dumps(self.data,ensure_ascii=False,separators=(',',':')))
            return
        ep=self.episode(id);previous=self._published.get(id,{})
        fields=self._fields(ep)
        changes={key:ep[key] for key,value in fields.items() if previous.get(key)!=value}
        removed=list(previous.keys()-fields.keys());self._published[id]=fields
        if changes or removed:self.episodeChanged.emit(json.dumps({'id':id,'changes':changes,'removed':removed},ensure_ascii=False,separators=(',',':')))
    @Slot(result=str)
    def lessonProvider(self):
        name=self.provider.split('-')[0]
        return json.dumps({'choice':self.provider,'hasKey':name in self.keys,
                           'model':self.models.get(name,MODELS.get(name,''))})
    def saveProvider(self):
        if self.read_only:return
        config=json.loads(CONFIG.read_text(encoding='utf-8')) if CONFIG.exists() else {}
        config.update(lessonProvider=self.provider,lessonModels=self.models)
        save_json(CONFIG,config)
    @Slot(str,result=bool)
    def setLessonProvider(self,choice):
        if choice not in CHOICES or self.jobs or self.queue or self.pending_chatgpt or (self.account and self.account.state.get('state') in ('waiting','connecting')):
            self.status.emit('Finish preparation or cancel sign-in before switching providers.')
            return False
        self.provider=choice
        self.saveProvider()
        return True
    @Slot(result=bool)
    def configureLessonKey(self):
        from PySide6.QtWidgets import QLineEdit
        import re
        if not self.provider.endswith('-api') or self.jobs or self.queue:return False
        name=self.provider.split('-')[0]
        model,ok=QInputDialog.getText(self.window,NAMES[name]+' API','Model ID',text=self.models.get(name,MODELS[name]))
        if not ok:return False
        if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,99}',model.strip()):
            self.status.emit('Enter a valid model ID.');return False
        key,ok=QInputDialog.getText(self.window,NAMES[name]+' API','Personal API key for this session. API usage may incur charges.',QLineEdit.EchoMode.Password)
        if not ok or not key.strip():return False
        self.keys[name]=key.strip()
        self.models[name]=model.strip()
        self.saveProvider()
        return True
    @Slot(result=bool)
    def forgetLessonKey(self):
        if self.jobs or self.queue:return False
        self.keys.pop(self.provider.split('-')[0],None)
        return True
    def generationOptions(self):
        if self.provider=='chatgpt':return {}
        name=self.provider.split('-')[0]
        return {'provider':Provider(self.provider,self.manual.ask,proxy_address(),self.keys.get(name,''),self.models.get(name,''))}
    @Slot(result=str)
    def chatgptState(self):return json.dumps(self.account.state if self.account else {'connected':False,'state':'disconnected'})
    @Slot()
    def connectChatGPT(self):
        if self.jobs:self.status.emit('Wait for preparation to finish or cancel it before connecting ChatGPT.');return
        if self.account:self.account.login()
    @Slot()
    def refreshChatGPT(self):
        if self.account:self.account.refresh()
    @Slot()
    def cancelChatGPTLogin(self):
        self.pending_chatgpt.clear()
        if self.account:self.account.cancel_login()
    @Slot()
    def disconnectChatGPT(self):
        if self.jobs or self.queue:self.status.emit('Cancel preparation before signing out.');return
        self.pending_chatgpt.clear()
        if self.account:self.account.logout()
    def resumeChatGPT(self):
        pending=self.pending_chatgpt[:];self.pending_chatgpt.clear()
        for ident in pending:self.prepareEpisode(ident)
    def flush(self):
        self.save_timer.stop()
        self.progress_save_timer.stop()
        if not self.read_only:save_json(STATE,self.data,compact=True)
    @Slot(result=str)
    def load(self):return json.dumps(self.data,ensure_ascii=False)
    @Slot(str)
    def reportReady(self,raw):
        metrics=json.loads(raw);metrics['nativeReadyMs']=round((time.perf_counter()-_BOOT_TIME)*1000)
        print('STUDIO_READY '+json.dumps(metrics),flush=True)
        if self.read_only and '--quick-check' in sys.argv and hasattr(self.window,'capture'):
            QTimer.singleShot(500,self.window.capture)
    def episode(self,id):return next(x for x in self.data['episodes'] if x['id']==id)
    @Slot(str)
    def selectLearningEpisode(self,id):
        ep=self.episode(id);language=ep.get('language','hy')
        prefs=self.data.setdefault('learningView',{})
        prefs['language']=language;prefs.setdefault('episodes',{})[language]=id
        if self.window:self.window.setWindowTitle('Video Studio · '+LANG_NAMES[language])
        self.save_timer.start(400)
    @Slot()
    def configureProxy(self):
        value,ok=QInputDialog.getText(self.window,'YouTube connection','Local HTTP proxy (blank for direct). Restart the app after changing it.',text=proxy_address())
        if not ok:return
        from urllib.parse import urlparse
        try:
            p=urlparse(value)
            if value and (p.scheme!='http' or p.hostname not in ('127.0.0.1','localhost') or not p.port or p.username):raise ValueError('Use a local HTTP proxy such as http://127.0.0.1:7890, without a password.')
            config=json.loads(CONFIG.read_text(encoding='utf-8')) if CONFIG.exists() else {}
            config['proxy']=value;save_json(CONFIG,config);self.status.emit('Connection setting saved. Restart the app to apply it.')
        except Exception as e:self.status.emit(str(e))
    @Slot(str,str,str)
    def answer(self,id,key,value):
        self.episode(id).setdefault('answers',{})[key]=value;self.save_timer.start(600)
    @Slot()
    def signIn(self):
        self.window.youtube_session.show_login()
    @Slot(str)
    def verifyYouTube(self,id):
        if self.busy(id):return
        ep=self.episode(id)
        self.youtube_retry_id=id
        self.window.youtube_session.show_login(QUrl('https://www.youtube.com/watch?v='+ep['videoId']))
        self.status.emit('Check this video in the app window. Complete any verification, then return to retry preparation.')
    def resumeYouTubePreparation(self):
        id=getattr(self,'youtube_retry_id',None);self.youtube_retry_id=None
        if id:self.prepareEpisode(id)
    @Slot(str)
    def openSubtitleSource(self,key):
        urls={'amara':'https://amara.org/','hnarti':'https://linktr.ee/hnarti_official','mozilla':'https://bugzilla.mozilla.org/show_bug.cgi?id=1092510'}
        if key=='files':QDesktopServices.openUrl(QUrl.fromLocalFile(str(DATA/'subtitle-samples')))
        elif key in urls:QDesktopServices.openUrl(QUrl(urls[key]))
    @Slot(str,str)
    @Slot(str,str,str)
    def add(self,url,title,language=None):
        try:
            language=language or self.data.get('learningView',{}).get('language','hy')
            if language not in LANG_NAMES:raise ValueError('Unsupported learning language.')
            id=uuid.uuid4().hex
            self.data['episodes'].append({'id':id,'language':language,'videoId':video_id(url),'title':title or 'New episode','cues':[],'status':'Subtitles not prepared','answers':{}})
            self.commit();self.prepareEpisode(id)
        except Exception as e:self.status.emit(str(e))
    @Slot(str,str)
    def importSubtitles(self,id,lang):
        if self.busy(id):return
        path,_=QFileDialog.getOpenFileName(self.window,'Import '+lang+' subtitles','','Subtitles (*.srt *.vtt *.json)')
        if not path:return
        self.importSubtitlePath(id,lang,path)
    def importSubtitlePath(self,id,lang,path):
        if self.busy(id):return False
        try:
            ep=self.episode(id)
            cues=parse_captions(Path(path).read_text(encoding='utf-8-sig'),preserve_lines=ep.get('language')=='zh')
            if ep.get('language')=='zh':simplify_cues(cues)
            if ep.get('language')=='en':
                ep['cues']=cues;ep['captionSource']='Imported English subtitles';ep['preparationState']='ready';ep['youtubeVerificationRequired']=False
            elif lang=='en':
                if not ep['cues']:raise ValueError('Import the original subtitles first.')
                align_english(ep['cues'],cues)
                for cue in ep['cues']:cue['enEdited']=bool(cue.get('en'))
            else:
                ep['cues']=cues;ep['captionSource']='Imported '+LANG_NAMES[ep.get('language','hy')]+' subtitles';ep.pop('workbookFingerprint',None)
                ep['preparationState']='stale'
            ep['status']='Imported subtitles — verify timing and wording';self.commit(id)
            if lang!='en' and ep.get('language')!='en':self.prepareEpisode(id)
            return True
        except Exception as e:self.status.emit(str(e));return False
    @Slot(str,str)
    def openDownloader(self,id,provider):
        from downloader import SubtitleDownloader,PROVIDERS
        if provider not in PROVIDERS:return
        window=SubtitleDownloader(self.window,self.episode(id),provider,DATA/'downloaded-subtitles',self.importSubtitlePath)
        self.download_windows.append(window);window.destroyed.connect(lambda:self.download_windows.remove(window));window.show()
    def busy(self,id):
        if self.running_id==id or any(item[0]==id for item in self.queue):
            self.status.emit('This episode is being prepared. Cancel preparation before changing its transcript.');return True
        return False
    def job(self,id,fn):
        if self.busy(id):return
        self.queue.append((id,fn));self.episode(id).update(preparationState='queued',preparationProgress={'state':'queued','label':'Waiting for the previous episode','percent':None,'etaSeconds':None},status='Queued for subtitle and workbook preparation');self.commit(id);self.start_next()
    def start_next(self):
        if self.jobs or not self.queue:return
        id,fn=self.queue.pop(0);self.running_id=id
        snapshot=json.loads(json.dumps(self.episode(id)))
        worker=Worker(lambda log,checkpoint,cancel:fn(snapshot,log,checkpoint,cancel));self.jobs.append(worker)
        tracker=ProgressTracker()
        self.episode(id)['preparationProgress']=tracker.update({'stage':'starting','label':'Starting preparation'})
        self.episode(id).update(preparationState='running',status='Preparing this episode…');self.commit(id)
        def update(result):self.episode(id).update(json.loads(result));self.commit(id)
        def progress(value):
            if value.startswith(PREFIX):
                event=tracker.update(json.loads(value[len(PREFIX):]))
                if getattr(worker,'cancel_requested',False):event.update(state='cancelling',etaSeconds=None)
                self.episode(id)['preparationProgress']=event
                self.preparationProgress.emit(json.dumps({'episodeId':id,'progress':event}))
                if not self.read_only and not self.progress_save_timer.isActive():self.progress_save_timer.start(5000)
            else:self.status.emit(self.episode(id)['title']+': '+value)
        def terminal(state):
            event={**self.episode(id).get('preparationProgress',{}),'state':state,'etaSeconds':None}
            if state=='ready':event.update(label='Subtitles and learning unit ready',percent=100)
            self.episode(id)['preparationProgress']=event
            self.preparationProgress.emit(json.dumps({'episodeId':id,'progress':event}))
        def failed(error):
            action=error.startswith('ACTION_REQUIRED:')
            if action and 'youtube' in error.lower():self.episode(id)['youtubeVerificationRequired']=True
            state='cancelled' if getattr(worker,'cancel_requested',False) or error.startswith('Cancelled.') else 'needs-action' if action else 'failed'
            terminal(state)
            self.episode(id).update(preparationState=state,status=error.removeprefix('ACTION_REQUIRED: ') if action else 'Preparation stopped: '+error);self.commit(id);progress(error)
        def done(result):
            terminal(json.loads(result).get('preparationState','ready'))
            update(result);progress(json.loads(result).get('status','Preparation finished.'))
        def finished():
            self.flush();self.jobs.remove(worker);self.running_id=None;worker.deleteLater();self.start_next()
        worker.progress.connect(progress);worker.checkpoint.connect(update);worker.done.connect(done);worker.failed.connect(failed);worker.finished.connect(finished);worker.start()
    @Slot(str)
    def cancelPreparation(self,id):
        self.pending_chatgpt=[ident for ident in self.pending_chatgpt if ident!=id]
        self.queue=[item for item in self.queue if item[0]!=id]
        if self.running_id==id:
            self.jobs[0].cancel_requested=True;self.jobs[0].cancel.set()
            self.episode(id)['preparationProgress']={**self.episode(id).get('preparationProgress',{}),'state':'cancelling','etaSeconds':None};self.commit(id)
            self.status.emit('Cancellation requested. Waiting for the current operation to stop…')
        else:self.episode(id).update(preparationState='cancelled',preparationProgress={'state':'cancelled','etaSeconds':None},status='Preparation cancelled. Retry when ready.');self.commit(id)
    @Slot(str)
    def prepareEpisode(self,id):
        if self.episode(id).get('language')=='en':
            provider=self.window.youtube_session.download_context if self.window else None
            self.job(id,lambda ep,log,checkpoint,cancel:prepare_english(ep,proxy_address(),log,checkpoint,cancel,session_provider=provider))
            return
        if self.provider.endswith('-api') and self.provider.split('-')[0] not in self.keys:
            name=NAMES[self.provider.split('-')[0]]
            self.episode(id).update(status='Set your '+name+' API key in Settings for this session, then retry.',preparationState='needs-action')
            self.commit(id)
            self.status.emit(self.episode(id)['status'])
            return
        if self.provider=='chatgpt' and self.account and not self.account.state.get('connected'):
            if id not in self.pending_chatgpt:self.pending_chatgpt.append(id)
            self.status.emit('Connect ChatGPT to prepare translations and this episode’s learning unit.')
            self.chatgptRequired.emit();return
        from youtube_source import needs_verification
        if needs_verification(self.episode(id).get('status','')):self.episode(id)['youtubeVerificationRequired']=True
        options=self.generationOptions()
        if self.window:options['session_provider']=self.window.youtube_session.download_context
        if self.window:options['website_fetcher']=self.window.auto_subtitles.fetch
        self.job(id,lambda ep,log,checkpoint,cancel:prepare(ep,proxy_address(),log,checkpoint,cancel,**options))
    @Slot(str)
    def downloadSubtitles(self,id):self.prepareEpisode(id)
    @Slot(str)
    def findCommunitySubtitles(self,id):
        if self.episode(id).get('language','hy')!='hy':return
        options=self.generationOptions()
        def work(ep,log,checkpoint,cancel):
            from subtitle_sources import discover_amara
            result=discover_amara(ep,proxy_address(),log,cancel,DATA/'preparation'/ep['id'])
            if not result:return {'status':'No matching published Amara Armenian/English tracks found. Try the listed sources or import SRT/VTT.','preparationState':'idle'}
            checkpoint(result);ep.update(result)
            if ep.get('cues'):return prepare(ep,proxy_address(),log,checkpoint,cancel,**options)
            if not result.get('externalEnglish'):return dict(result,status='A matching community entry exists, but its subtitle download is unavailable. See subtitle sources.',preparationState='needs-armenian')
            return dict(result,status='English community subtitles downloaded. Armenian captions or ASR are still needed.',preparationState='needs-armenian')
        self.job(id,work)
    @Slot(str)
    def transcribe(self,id):
        if self.busy(id):return
        language=self.episode(id).get('language','hy')
        options=self.generationOptions() if language!='en' else {}
        path,_=QFileDialog.getOpenFileName(self.window,'Choose your video/audio file for transcription','','Media (*.mp4 *.webm *.mkv *.mp3 *.wav *.m4a *.ogg)')
        if not path:return
        def work(ep,log,checkpoint,cancel):
            cues=transcribe_audio(path,log,cancel,language=language)
            if not cues:raise ValueError('No speech detected.')
            if language=='zh':simplify_cues(cues)
            media='media-'+uuid.uuid4().hex+Path(path).suffix.lower();shutil.copy2(path,DATA/media)
            if language=='en':
                return {'cues':cues,'localMedia':media,'mediaKind':'episode','mediaLabel':'Your local episode','captionSource':'Whisper English ASR draft','preparationState':'ready','status':'English transcription ready. Review ASR wording against the audio.'}
            value={'cues':cues,'localMedia':media,'workbookFingerprint':None,'captionSource':'Whisper '+LANG_NAMES[language]+' ASR draft','status':'ASR saved; preparing translation and workbook'}
            checkpoint(value);ep.update(value)
            return dict(prepare(ep,proxy_address(),log,checkpoint,cancel,**options),localMedia=media)
        self.job(id,work)
    @Slot(str)
    def translate(self,id):self.prepareEpisode(id)
    @Slot(str,int,str,str)
    def editCue(self,id,index,hy,en):
        try:
            if self.busy(id):return
            if not hy.strip():raise ValueError('Subtitle text cannot be empty.')
            ep=self.episode(id);cue=ep['cues'][index]
            if ep.get('language')=='zh':hy=simplified(hy)
            if cue['hy']!=hy and ep.get('language')!='en':
                for field in ('words','sourceText','publisherPinyin','publisherEnglish'):cue.pop(field,None)
                ep.pop('workbookFingerprint',None)
                ep.update(preparationState='stale',status='Transcript changed. Regenerate the unit to refresh word meanings and exercises.')
            cue.update(hy=hy,en=en,enEdited=True);self.commit(id)
        except Exception as e:self.status.emit(str(e))
    @Slot(str)
    def attachMedia(self,id):
        if self.busy(id):return
        ep=self.episode(id)
        path,_=QFileDialog.getOpenFileName(self.window,'Attach your episode video','','Video (*.mp4 *.webm *.mkv)')
        if not path:return
        media='media-'+uuid.uuid4().hex+Path(path).suffix.lower()
        shutil.copy2(path,DATA/media)
        ep.update(localMedia=media,mediaKind='episode',mediaLabel='Your local episode',cues=[],captionSource='Import English subtitles matching this video.',status='Video attached. Import its matching English SRT / VTT.',preparationState='idle')
        ep.pop('preparationProgress',None)
        self.commit(id)
    @Slot(str,str)
    def setEpisodeVideo(self,id,url):
        if self.busy(id):return
        try:
            vid=video_id(url);ep=self.episode(id)
            ep.update(videoId=vid,mediaKind='custom',mediaLabel='Your YouTube video',cues=[],captionSource='Prepare subtitles for this video.',status='Video changed. Fetch matching English captions.',preparationState='idle')
            ep.pop('localMedia',None);ep.pop('preparationProgress',None);self.commit(id)
        except Exception as e:self.status.emit(str(e))
    @Slot()
    def export(self):
        path,_=QFileDialog.getSaveFileName(self.window,'Export learning backup','video-studio-backup.json','JSON (*.json)')
        if path:save_json(path,self.data);self.status.emit('Backup exported.')

class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):print('HTTP',args,flush=True)
    def do_GET(self):
        if self.path.startswith('/data/'):
            name=self.path.split('/')[-1]
            if not name.startswith('media-') or '/' in name or '\\' in name:self.send_error(403);return
            path=DATA/name
            if not path.is_file():self.send_error(404);return
            size=path.stat().st_size;start=0;end=size-1
            import re
            m=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers.get('Range',''))
            if m:start=int(m[1]);end=min(int(m[2]) if m[2] else end,end)
            if start>end:self.send_error(416);return
            self.send_response(206 if m else 200);self.send_header('Content-Type',mimetypes.guess_type(name)[0] or 'application/octet-stream');self.send_header('Accept-Ranges','bytes');self.send_header('Content-Length',str(end-start+1))
            if m:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
            self.end_headers()
            with path.open('rb') as f:
                f.seek(start);left=end-start+1
                while left:
                    chunk=f.read(min(left,65536))
                    try:self.wfile.write(chunk)
                    except (BrokenPipeError,ConnectionResetError):break
                    left-=len(chunk)
            return
        super().do_GET()

def main():
    if '--self-check' in sys.argv:
        from desktop_check import run
        raise SystemExit(run(sys.argv[sys.argv.index('--self-check')+1]))
    from urllib.parse import urlparse
    if not CONFIG.exists():save_json(CONFIG,{'proxy':default_proxy()})
    proxy=proxy_address()
    if proxy:
        os.environ['QTWEBENGINE_CHROMIUM_FLAGS']=os.environ.get('QTWEBENGINE_CHROMIUM_FLAGS','')+' --proxy-server='+proxy+' --proxy-bypass-list=localhost;127.0.0.1'
        parsed=urlparse(proxy);QNetworkProxy.setApplicationProxy(QNetworkProxy(QNetworkProxy.ProxyType.HttpProxy,parsed.hostname,parsed.port));os.environ['HTTPS_PROXY']=proxy;os.environ['HTTP_PROXY']=proxy;os.environ['NO_PROXY']='127.0.0.1,localhost'
    else:QNetworkProxy.setApplicationProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
    app=QApplication(sys.argv);app.setApplicationName('Video Studio');app.setWindowIcon(QIcon(str(ROOT/'ui'/'assets'/'logo-bold-v7.png')))
    diagnostic='--screenshot' in sys.argv
    saved_profile=diagnostic and '--saved-profile' in sys.argv
    lock=QLockFile(str(DATA/('diagnostic.lock' if diagnostic and not saved_profile else 'studio.lock')));lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        client=QLocalSocket();client.connectToServer('ArmenianVideoStudio');client.waitForConnected(500);client.write(b'login' if '--login' in sys.argv else b'activate');client.waitForBytesWritten(500);return
    window=QMainWindow();window.setWindowTitle('Video Studio · Armenian · English · Chinese');window.setWindowIcon(app.windowIcon());window.resize(1380,960)
    instance_server=QLocalServer(window)
    if not diagnostic:
        QLocalServer.removeServer('ArmenianVideoStudio');instance_server.listen('ArmenianVideoStudio')
        def activate():
            client=instance_server.nextPendingConnection()
            window.showNormal();window.raise_();window.activateWindow()
            if client:
                def receive():
                    command=bytes(client.readAll())
                    if command==b'login':window.youtube_session.show_login()
                    client.deleteLater()
                if client.bytesAvailable():receive()
                else:client.readyRead.connect(receive)
        instance_server.newConnection.connect(activate)
    # Read this app's saved YouTube records before Chromium locks its database.
    # Qt's live cookie notifications take precedence once they are available.
    from session import read_app_youtube_cookies
    initial_cookies=read_app_youtube_cookies(DATA/'browser-profile') if not diagnostic or saved_profile else []
    view=QWebEngineView();window.setCentralWidget(view)
    view.settings().setAttribute(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled,True)
    if '--verify-playback' in sys.argv:view.settings().setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture,False)
    class Page(QWebEnginePage):
        def javaScriptConsoleMessage(self,level,message,line,source):print('JS',message,flush=True)
        def acceptNavigationRequest(self,url,kind,main_frame):
            from session import is_youtube_session_url
            if main_frame and is_youtube_session_url(url):
                window.youtube_session.show_login(url);return False
            return super().acceptNavigationRequest(url,kind,main_frame)
    profile=QWebEngineProfile('studio-diagnostic' if diagnostic and not saved_profile else 'studio-youtube',view)
    profile_dir=DATA/('diagnostic-browser' if diagnostic and not saved_profile else 'browser-profile')
    profile.setPersistentStoragePath(str(profile_dir));profile.setCachePath(str(profile_dir/'cache'))
    profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
    profile.setHttpCacheMaximumSize(128*1024*1024)
    from session import YouTubeSession
    window.youtube_session=YouTubeSession(profile,window,DATA,diagnostic,initial_cookies=initial_cookies)
    from auto_subtitles import AutoSubtitleService
    window.auto_subtitles=AutoSubtitleService(window,DATA)
    view.setPage(Page(profile,view))
    def fullscreen(request):
        request.accept()
        if request.toggleOn():
            window.was_maximized=window.isMaximized();window.showFullScreen()
        elif getattr(window,'was_maximized',False):window.showMaximized()
        else:window.showNormal()
    view.page().fullScreenRequested.connect(fullscreen)
    # YouTube's iframe Sign in button opens a new window. It must use this
    # profile, not the unrelated login state of the system's default browser.
    def open_popup(request):
        route_browser_popup(request,window.youtube_session)
    view.page().newWindowRequested.connect(open_popup)
    window.youtube_session.returned.connect(lambda:view.page().runJavaScript('window.onYouTubeSessionUpdated?.()'))
    view.page().renderProcessTerminated.connect(lambda status,code:print('RENDERER EXIT',status,code,flush=True))
    view.page().permissionRequested.connect(lambda p:p.grant() if p.permissionType()==QWebEnginePermission.PermissionType.MediaAudioCapture and p.origin().host()=='127.0.0.1' else p.deny())
    server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT/'ui')));threading.Thread(target=server.serve_forever,daemon=True).start()
    window.chatgpt=ChatGPTConnection(window,diagnostic=diagnostic)
    bridge=Bridge(window,read_only=diagnostic);channel=QWebChannel();channel.registerObject('studio',bridge);view.page().setWebChannel(channel)
    if '--chinese' in sys.argv:
        bridge.data['learningView']={'language':'zh','episodes':{'zh':'mandarin-intro'}}
    elif '--english' in sys.argv or (diagnostic and '--verify-english' in sys.argv):
        bridge.data['learningView']={'language':'en','episodes':{'en':'english-friends-unit-4'}}
    window.youtube_session.primaryReturned.connect(bridge.resumeYouTubePreparation)
    if diagnostic and '--preview-series' in sys.argv:
        preview=DATA/'preparation'/'banakum-s1e1'/'prepared-episode.json'
        if preview.exists():bridge.data={'episodes':[json.loads(preview.read_text(encoding='utf-8'))]}
    if diagnostic and '--verify-progress' in sys.argv:
        import time
        ep=bridge.data['episodes'][0]
        ep.update(title='Progress layout preview',preparationState='running',
                  preparationProgress={'stage':'asr','label':'Generating Armenian subtitles from audio',
                  'state':'running','completed':180,'total':386,'unit':'seconds','percent':46.6,
                  'etaSeconds':720,'updatedAt':time.time()},status='Layout preview only · no preparation job is running')
    if '--verify-workbook' in sys.argv:
        fixture=DATA/'preparation'/'synthetic-bridge-test'/'verified-result.json'
        if fixture.exists():
            ep=json.loads(fixture.read_text(encoding='utf-8'));ep.update(id='synthetic-test-preview',videoId='',title='Synthetic test dialogue · hover and workbook verification',answers={})
            bridge.data={'episodes':[ep]}
    view.load(QUrl(f'http://127.0.0.1:{server.server_port}/index.html'));window.show()
    def close(event):
        if bridge.jobs:bridge.status.emit('Preparation is still running. Use Cancel preparation, then close after it stops.');event.ignore()
        else:
            if not diagnostic:bridge.flush()
            window.youtube_session.close_all()
            event.accept()
    window.closeEvent=close
    if '--verify-chatgpt' in sys.argv:
        def check_account_panel():
            view.page().runJavaScript('!!document.querySelector("#chatgpt-account")',account_panel_ready)
        def account_panel_ready(ready):
            if not ready:QTimer.singleShot(500,check_account_panel);return
            view.page().runJavaScript('document.querySelector("#chatgpt-account").click();JSON.stringify({panel:document.querySelector("#chatgpt-dialog").open,button:document.querySelector("#chatgpt-account").textContent,accountText:document.querySelector("#chatgpt-dialog").innerText})',lambda value:(DATA/'chatgpt-ui-check.json').write_text(str(value),encoding='utf-8'))
            QTimer.singleShot(1500,lambda:window.grab().save(str(DATA/'chatgpt-preview.png')))
        QTimer.singleShot(1000,check_account_panel)
    if '--screenshot' in sys.argv:
        def capture():
            view.page().runJavaScript('JSON.stringify({title:document.title,text:document.body.innerText,ready:document.readyState,metrics:window.__studioMetrics,language:current.language||"hy",cueCount:current.cues.length,starterCounts:Object.fromEntries(library.episodes.map(e=>[e.id,e.cues.length])),playerState:player?.getPlayerState?.(),playbackTime:player?.getCurrentTime?.(),hoverVisible:!document.querySelector("#word-tooltip").hidden})',lambda result:(ROOT/('workbook-diagnostic.json' if '--verify-workbook' in sys.argv else 'ui-diagnostic.json')).write_text(str(result),encoding='utf-8'))
            window.grab().scaledToWidth(1400).save(str(ROOT/('workbook-preview.png' if '--verify-workbook' in sys.argv else 'preview.png')));QTimer.singleShot(1000,app.quit)
        window.capture=capture
        view.loadFinished.connect(lambda ok:print('LOAD',ok,view.url().toString(),flush=True))
        view.page().loadingChanged.connect(lambda info:print('NETWORK',info.errorCode(),info.errorString(),flush=True))
        if '--verify-english' in sys.argv:
            preview_ready=[False]
            def english_preview(ready):
                if not ready or preview_ready[0]:return
                preview_ready[0]=True;english_wait.stop()
                view.page().runJavaScript("document.querySelector('.prepare').open=true;")
                QTimer.singleShot(1500,lambda:window.grab().scaledToWidth(1400).save(str(ROOT/'english-preview.png')))
                QTimer.singleShot(2000,lambda:view.page().runJavaScript("document.querySelector('[data-tab=details]').click();document.querySelector('.workbook').scrollIntoView();"))
                QTimer.singleShot(3500,lambda:window.grab().scaledToWidth(1400).save(str(ROOT/'english-workbook-preview.png')))
                QTimer.singleShot(4000,app.quit)
            english_wait=QTimer();english_wait.timeout.connect(lambda:view.page().runJavaScript("typeof current!=='undefined' && current?.id==='english-friends-unit-4' && !!document.querySelector('[data-tab=details]')",english_preview));english_wait.start(500)
        if '--verify-playback' in sys.argv:
            QTimer.singleShot(33000,lambda:view.page().runJavaScript('window.scrollTo(0,0)'))
            QTimer.singleShot(2000,lambda:view.page().runJavaScript('document.querySelector("#load-video").click()'))
            playback_check=QTimer();playback_check.timeout.connect(lambda:view.page().runJavaScript('if(player?.getPlayerState?.()===-1||player?.getPlayerState?.()===5){player.mute();player.playVideo();}'));playback_check.start(1500)
        if '--verify-workbook' in sys.argv:
            QTimer.singleShot(20000,lambda:view.page().runJavaScript('document.querySelector("[data-tab=details]").click();document.querySelector("#activity").scrollIntoView();'))
            QTimer.singleShot(21500,lambda:view.page().runJavaScript('document.querySelector(".cue .hy-word")?.focus();'))
        if '--verify-compact-player' in sys.argv:
            # Compare the visible whole iframe at the same paused frame.
            QTimer.singleShot(26000,lambda:view.page().runJavaScript("player?.pauseVideo?.();const f=document.querySelector('#video-area iframe');if(f)f.style.cssText='width:100%;height:100%;transform:none';"))
            QTimer.singleShot(29000,lambda:window.grab().scaledToWidth(1400).save(str(ROOT/'player-before.png')))
            QTimer.singleShot(30000,lambda:view.page().runJavaScript("document.querySelector('#video-area iframe')?.removeAttribute('style');"))
        if '--verify-progress' in sys.argv:QTimer.singleShot(5000,capture)
        if '--verify-watch-layout' in sys.argv:
            # Offline layout fixture only: no playback or authentication claim.
            QTimer.singleShot(4000,lambda:view.page().runJavaScript('''
                player?.destroy?.();player={getCurrentTime:()=>407,getDuration:()=>2335,getPlayerState:()=>2,isMuted:()=>false};
                document.querySelector('#player')?.remove();
                document.querySelector('#video-note').textContent='Layout check · playback clock fixed at 06:47';
                playbackTick();WatchView.wake();
            '''))
            def inspect_watch():
                view.page().runJavaScript('''JSON.stringify((()=>{
                    const rect=s=>{const r=document.querySelector(s).getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height}};
                    return {video:rect('.video-pane'),lyrics:rect('.lyrics-panel'),scroll:rect('#lyrics-scroll'),active:rect('.lyric.current'),rows:document.querySelectorAll('.lyric').length};
                })())''',lambda result:(ROOT/'watch-layout-diagnostic.json').write_text(str(result),encoding='utf-8'))
            QTimer.singleShot(7000,inspect_watch)
            QTimer.singleShot(8000,capture)
        QTimer.singleShot(35000,capture)
    if '--login' in sys.argv:QTimer.singleShot(1500,window.youtube_session.show_login)
    requested_episode=next((arg.split('=',1)[1] for arg in sys.argv if arg.startswith('--prepare-episode=')),None)
    if requested_episode and not diagnostic and any(e['id']==requested_episode for e in bridge.data['episodes']):
        def resume_episode():
            view.page().runJavaScript('openEpisode('+json.dumps(requested_episode)+')')
            bridge.prepareEpisode(requested_episode)
        QTimer.singleShot(2500,resume_episode)
    app.exec();window.chatgpt.close();server.shutdown();lock.unlock()
if __name__=='__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    main()
