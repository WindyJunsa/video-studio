"""Bounded GUI-thread website automation bridged to the background preparation worker."""
import json,threading,time,uuid,re
from pathlib import Path
from PySide6.QtCore import QObject,Signal,Slot,QTimer,QUrl,Qt
from PySide6.QtWidgets import QMainWindow,QLabel,QVBoxLayout,QWidget,QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEngineProfile,QWebEnginePage,QWebEngineDownloadRequest
from core import parse_captions,save_json

ROOT=Path(__file__).parent
PROVIDERS=[('DownSub','https://downsub.com/'),('SaveSubs','https://savesubs.com/')]

class Ticket:
    def __init__(self,ep,cancel):
        self.ep=ep;self.cancel=cancel;self.done=threading.Event();self.result={};self.error=None;self.message='Starting automatic subtitle download…'

class AutoSubtitleService(QObject):
    requested=Signal(object)
    def __init__(self,parent,data):
        super().__init__(parent);self.data=Path(data);self.current=None;self.verifications=[]
        self.profiles={}
        self.requested.connect(self.start,Qt.ConnectionType.QueuedConnection)
    def fetch(self,ep,log,cancel):
        """Call from a worker, never from the GUI thread."""
        work=self.data/'preparation'/ep['id'];cache=work/'web-captions.json'
        if cache.exists():
            result=json.loads(cache.read_text(encoding='utf-8'))
            if result.get('cues'):log('Using saved website captions.');return result
        ticket=Ticket(ep,cancel);self.requested.emit(ticket);last=None;start=time.monotonic()
        while not ticket.done.wait(.2):
            if ticket.message!=last:log(ticket.message);last=ticket.message
            if cancel.is_set():
                ticket.done.wait(2);raise RuntimeError('Subtitle download cancelled.')
            if time.monotonic()-start>150:
                cancel.set();raise RuntimeError('Subtitle download timed out; no background retry loop remains.')
        if ticket.error:raise RuntimeError(ticket.error)
        if ticket.result.get('cues'):save_json(cache,ticket.result)
        return ticket.result
    @Slot(object)
    def start(self,ticket):
        if self.current:
            ticket.error='A website subtitle request is already active.';ticket.done.set();return
        remaining=[]
        for episode_id,window in self.verifications:
            if episode_id==ticket.ep['id']:window.close();window.deleteLater()
            else:remaining.append((episode_id,window))
        self.verifications=remaining
        self.current=ticket;self.provider_index=-1;self.results={};self.attempts=[];self.next_provider()
    def next_provider(self):
        self.provider_index+=1;self.cleanup()
        if self.current.cancel.is_set():self.finish(error='Subtitle download cancelled.');return
        if self.provider_index>=len(PROVIDERS):
            self.results['subtitleSearchResults']=self.attempts;self.finish(self.results);return
        self.name,url=PROVIDERS[self.provider_index];self.current.message='Automatically checking '+self.name+'…'
        self.submitted=False;self.downloaded=[];self.awaiting=None;self.busy_js=False;self.started=time.monotonic();self.last_notice=0;self.waiting_download=False;self.request=None
        profile=self.profiles.get(self.name)
        if profile is None:
            profile=QWebEngineProfile(self);self.profiles[self.name]=profile
            profile.downloadRequested.connect(self.download)
        self.window=QMainWindow();self.window.setWindowTitle(self.name+' · automatic subtitle preparation');self.window.resize(1050,800)
        root=QWidget();layout=QVBoxLayout(root);self.label=QLabel('Automatically preparing subtitles. Verification, if requested, must be completed personally.');self.label.setWordWrap(True);layout.addWidget(self.label)
        self.view=QWebEngineView();self.view.setPage(QWebEnginePage(profile,self.view));layout.addWidget(self.view);self.window.setCentralWidget(root)
        self.view.page().newWindowRequested.connect(lambda request:None) # No unsolicited ads/popups.
        self.view.load(QUrl(url));self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(900)
    def cleanup(self):
        if getattr(self,'timer',None):self.timer.stop();self.timer.deleteLater();self.timer=None
        if getattr(self,'request',None) and not self.request.isFinished():self.request.cancel()
        self.request=None
        if getattr(self,'window',None):self.view.stop();self.window.close();self.window.deleteLater();self.window=None
    def finish(self,result=None,error=None,keep_window=False):
        ticket=self.current
        if not ticket:return
        self.current=None
        if keep_window:
            self.timer.stop();self.timer.deleteLater();self.timer=None
            self.window.show();self.window.raise_();self.verifications.append((ticket.ep['id'],self.window));self.window=None
        else:self.cleanup()
        ticket.result=result or {};ticket.error=error;ticket.done.set()
    def tick(self):
        if not self.current:return
        if self.current.cancel.is_set():self.finish(error='Subtitle download cancelled.');return
        if time.monotonic()-self.started>55:
            self.attempts.append({'provider':self.name,'status':'Timed out after 55 seconds'});self.next_provider();return
        elapsed=int(time.monotonic()-self.started)
        if elapsed//10>self.last_notice:
            self.last_notice=elapsed//10
            self.current.message=f'{self.name}: '+('downloading captions' if self.waiting_download else 'waiting for caption results')+f' ({elapsed}/55 seconds)…'
        if self.busy_js or self.waiting_download:return
        self.busy_js=True
        ticket=self.current;generation=self.provider_index
        config={'url':'https://www.youtube.com/watch?v='+ticket.ep['videoId'],'submitted':self.submitted,'wanted':['hy','en'],'downloaded':self.downloaded}
        script=(ROOT/'auto_download.js').read_text(encoding='utf-8')+'\nJSON.stringify(subtitleAutomationStep('+json.dumps(config)+'))'
        def callback(raw):
            if self.current is not ticket or self.provider_index!=generation:return
            self.busy_js=False
            try:state=json.loads(raw or '{}')
            except (ValueError,TypeError):return
            kind=state.get('state')
            if kind=='submitted':self.submitted=True;ticket.message=self.name+': video link submitted; waiting for caption tracks…'
            elif kind=='needs_action':
                self.label.setText(state['message']);self.finish(error='ACTION_REQUIRED: '+self.name+': '+state['message'],keep_window=True)
            elif kind=='ready_download':
                self.awaiting=state['language'];self.waiting_download=True;ticket.message=self.name+': downloading '+self.awaiting+' subtitles…'
                config['downloadLanguage']=self.awaiting
                action=(ROOT/'auto_download.js').read_text(encoding='utf-8')+'\nJSON.stringify(subtitleAutomationStep('+json.dumps(config)+'))'
                def clicked(value):
                    if self.current is not ticket or self.provider_index!=generation:return
                    try:outcome=json.loads(value or '{}')
                    except (ValueError,TypeError):outcome={}
                    if outcome.get('state')=='needs_action':self.label.setText(outcome['message']);self.finish(error='ACTION_REQUIRED: '+outcome['message'],keep_window=True)
                    elif outcome.get('state')!='downloading':self.awaiting=None;self.waiting_download=False
                self.view.page().runJavaScript(action,clicked)
            elif kind in ('finished','no_captions','no_matching_track','unsupported_page'):
                self.attempts.append({'provider':self.name,'status':kind,**({'labels':state['labels']} if state.get('labels') else {})})
                if self.results.get('cues'):self.finish(self.results)
                else:self.next_provider()
        self.view.page().runJavaScript(script,callback)
    def download(self,request):
        if not self.current or not self.awaiting:
            request.cancel();return
        self.request=request;ticket=self.current;generation=self.provider_index;lang=self.awaiting
        suffix=Path(request.downloadFileName()).suffix.lower()
        if suffix not in ('.srt','.vtt','.json'):
            request.cancel();self.waiting_download=False;self.attempts.append({'provider':self.name,'status':'Unexpected download format'});self.next_provider();return
        folder=self.data/'preparation'/ticket.ep['id'];folder.mkdir(parents=True,exist_ok=True);path=folder/(self.name.lower()+'-'+lang+'-'+uuid.uuid4().hex+suffix)
        request.setDownloadDirectory(str(folder));request.setDownloadFileName(path.name)
        def complete():
            if not request.isFinished() or self.current is not ticket or self.provider_index!=generation:return
            self.waiting_download=False;self.awaiting=None
            try:
                if request.state()!=QWebEngineDownloadRequest.DownloadState.DownloadCompleted:raise ValueError('Download interrupted')
                if path.stat().st_size>5*1024*1024:raise ValueError('Subtitle file exceeds 5 MB')
                cues=parse_captions(path.read_text(encoding='utf-8-sig'))
                if lang=='hy':
                    letters=''.join(c['hy'] for c in cues);armenian=len(re.findall('[Ա-Ֆա-ֆև]',letters));all_letters=sum(c.isalpha() for c in letters)
                    if armenian/max(all_letters,1)<.5:raise ValueError('Downloaded text is not predominantly Armenian')
                    self.results.update(cues=cues,captionSource=self.name+' Armenian captions · review original/ASR wording')
                else:self.results['externalEnglish']=cues
                self.results.setdefault('subtitleSources',[]).append({'provider':self.name,'language':lang,'videoId':ticket.ep['videoId'],'file':path.name})
                self.downloaded.append(lang);ticket.message=self.name+': '+lang+' captions saved and imported automatically.'
            except Exception as error:
                self.attempts.append({'provider':self.name,'status':str(error)});self.next_provider()
        request.isFinishedChanged.connect(complete);request.accept()
