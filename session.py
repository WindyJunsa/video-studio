"""App-only persistent YouTube session. Cookie values never enter library JSON or logs."""
from http.cookiejar import Cookie
import json,threading,time,sqlite3
from contextlib import closing
from pathlib import Path
from PySide6.QtCore import QObject,QUrl,QTimer,Signal,Slot,Qt
from PySide6.QtWidgets import QMainWindow,QWidget,QVBoxLayout,QLabel,QPushButton
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEnginePage

domain_file=Path(__file__).with_name('google-domains.json')
GOOGLE_DOMAINS=set(json.loads(domain_file.read_text(encoding='utf-8'))['domains']) if domain_file.exists() else {'google.com'}
GOOGLE_SESSION_HOSTS={prefix+domain for domain in GOOGLE_DOMAINS for prefix in ('','www.','accounts.','consent.','myaccount.')}

def read_app_youtube_cookies(folder):
    """Fallback for Qt's empty cookie signal cache, scoped to this app only.

    Values stay in memory. Never read another browser's profile or decrypt
    encrypted records; let the in-app verification flow handle those.
    """
    database=Path(folder)/'Cookies'
    if not database.exists():return []
    result=[]
    try:
        with closing(sqlite3.connect(database.resolve().as_uri()+'?mode=ro',uri=True,timeout=2)) as connection:
            rows=connection.execute("SELECT host_key,name,value,path,is_secure,is_httponly,expires_utc,has_expires,length(encrypted_value) FROM cookies WHERE host_key='youtube.com' OR host_key LIKE '%.youtube.com'").fetchall()
        for host,name,value,path,secure,http_only,expiry,has_expiry,encrypted_length in rows:
            if encrypted_length or not value:continue
            expires=int(expiry/1000000-11644473600) if has_expiry else None
            cookie=Cookie(0,name,value,None,False,host,host.startswith('.'),host.startswith('.'),path or '/',True,bool(secure),expires,not has_expiry,None,None,{'HttpOnly':None} if http_only else {},False)
            if not cookie.is_expired():result.append(cookie)
    except sqlite3.Error:return []
    return result

def is_youtube_session_url(url):
    """Only YouTube and Google's real account/consent hosts share this session UI."""
    url=QUrl(url) if isinstance(url,str) else url
    host=url.host().lower()
    return url.scheme()=='https' and (host=='youtube.com' or host.endswith('.youtube.com') or host=='youtu.be' or host in GOOGLE_SESSION_HOSTS)

class SessionWindow(QMainWindow):
    returned=Signal()
    def closeEvent(self,event):
        self.returned.emit();event.accept()

class SessionPage(QWebEnginePage):
    navigationChecked=Signal(str,bool)
    def acceptNavigationRequest(self,url,kind,main_frame):
        # Remote account pages never receive the local workbook's WebChannel.
        if main_frame:
            allowed=is_youtube_session_url(url) or url.toString()=='about:blank'
            self.navigationChecked.emit(url.host(),allowed)
            return allowed
        return True

class YouTubeSession(QObject):
    returned=Signal()
    primaryReturned=Signal()
    contextRequested=Signal(object)
    def __init__(self,profile,parent,data,diagnostic=False,initial_cookies=None):
        super().__init__(parent);self.profile=profile;self.login_window=None;self.saved={};self.popup_windows=[];self.closing=False
        self.initial_cookies={(c.domain,c.path,c.name):c for c in initial_cookies or []}
        self.data=Path(data) if data else None;self.navigation_events=[]
        self.cookie_store=profile.cookieStore()
        self.cookie_store.cookieAdded.connect(self.add_cookie)
        self.contextRequested.connect(self.capture_context,Qt.ConnectionType.QueuedConnection)
        profile.cookieStore().cookieRemoved.connect(self.remove_cookie)
        profile.cookieStore().loadAllCookies()
        QTimer.singleShot(1500,profile.cookieStore().loadAllCookies)
    def key(self,c):return (c.domain(),c.path(),bytes(c.name()))
    def add_cookie(self,c):
        domain=c.domain().lstrip('.').lower()
        if domain=='youtube.com' or domain.endswith('.youtube.com'):self.saved[self.key(c)]=c
    def remove_cookie(self,c):
        self.saved.pop(self.key(c),None)
        self.initial_cookies.pop((c.domain(),c.path() or '/',bytes(c.name()).decode()),None)
    def cookies(self):
        result=[]
        for c in self.saved.values():
            expiry=None if c.isSessionCookie() else c.expirationDate().toSecsSinceEpoch()
            result.append(Cookie(0,bytes(c.name()).decode(),bytes(c.value()).decode(),None,False,c.domain(),bool(c.domain()),c.domain().startswith('.'),c.path() or '/',True,c.isSecure(),expiry,c.isSessionCookie(),None,None,{},False))
        return result
    def download_context(self,cancel):
        """Worker-safe refresh immediately before a download, not when queued."""
        ticket={'done':threading.Event(),'cancel':cancel};self.contextRequested.emit(ticket)
        started=time.monotonic()
        while not ticket['done'].wait(.1):
            if cancel.is_set():raise RuntimeError('Preparation cancelled.')
            if time.monotonic()-started>6:raise RuntimeError('Could not refresh the saved YouTube session. Retry preparation.')
        result=ticket['result'];folder=result.pop('fallback_folder',None);initial=result.pop('initial_cookies',[])
        if not result['cookies'] and folder:result['cookies']=read_app_youtube_cookies(folder)
        if not result['cookies']:result['cookies']=initial
        return result
    @Slot(object)
    def capture_context(self,ticket):
        self.cookie_store.loadAllCookies()
        def finish():
            # Snapshot only on the GUI thread; never write cookie values to disk.
            cookies=[c for c in self.cookies() if not c.is_expired()]
            fallback=None
            if not cookies and self.data:
                folder=Path(self.profile.persistentStoragePath()).resolve()
                if folder==(self.data/'browser-profile').resolve():fallback=folder
            ticket['result']={'cookies':cookies,
                              'user_agent':self.profile.httpUserAgent(),'fallback_folder':fallback,
                              'initial_cookies':[c for c in self.initial_cookies.values() if not c.is_expired()]}
            ticket['done'].set()
        QTimer.singleShot(800,finish)
    def create_window(self):
        win=SessionWindow(self.parent());win.setWindowTitle('YouTube sign-in · inside Video Studio');win.resize(1050,800)
        container=QWidget();layout=QVBoxLayout(container)
        notice=QLabel('This window belongs to Video Studio and uses the same saved session as its player.\nSign in here, then choose Return to video. The player will reload automatically.')
        notice.setWordWrap(True);layout.addWidget(notice)
        location=QLabel();location.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse);layout.addWidget(location)
        view=QWebEngineView();view.setPage(SessionPage(self.profile,view));layout.addWidget(view,1)
        view.urlChanged.connect(lambda url:location.setText('Website: '+url.scheme()+'://'+url.host()))
        def record(host,allowed):
            # Domain and decision only: never record authentication URLs,
            # queries, cookies, codes, account identifiers or form values.
            self.navigation_events.append({'host':host,'allowed':allowed})
            self.navigation_events=self.navigation_events[-30:]
            if self.data:
                from core import save_json
                save_json(self.data/'signin-navigation.json',{'events':self.navigation_events})
            if not allowed:notice.setText('The app stopped a redirect to '+host+'. Your sign-in has not been confirmed. Use Check YouTube session or report this hostname.')
        view.page().navigationChecked.connect(record)
        view.page().newWindowRequested.connect(self.open_request)
        check=QPushButton('Check YouTube session · after Google verification');check.clicked.connect(lambda:view.load(QUrl('https://www.youtube.com/')));layout.addWidget(check)
        done=QPushButton('Return to video · refresh player');done.clicked.connect(win.close);layout.addWidget(done)
        win.setCentralWidget(container);win.web_view=view
        def returned():
            view.stop();view.setUrl(QUrl('about:blank'))
            if not self.closing:self.returned.emit()
        win.returned.connect(returned)
        return win
    def show_login(self,url=None):
        if not self.login_window:
            self.login_window=self.create_window()
            self.login_window.returned.connect(lambda:self.primaryReturned.emit() if not self.closing else None)
        win=self.login_window
        if url is not None and is_youtube_session_url(url):win.web_view.load(QUrl(url))
        elif win.web_view.url().isEmpty() or win.web_view.url().toString()=='about:blank':win.web_view.load(QUrl('https://www.youtube.com/signin?next=%2F'))
        win.showNormal();win.raise_();win.activateWindow()
    def open_request(self,request):
        url=request.requestedUrl()
        if not is_youtube_session_url(url):return False
        win=self.create_window();self.popup_windows.append(win)
        # Preserve the actual popup request and opener; re-loading its URL can
        # discard request state needed by account sign-in flows.
        request.openIn(win.web_view.page())
        win.showNormal();win.raise_();win.activateWindow()
        return True
    def close_all(self):
        self.closing=True
        for win in ([self.login_window] if self.login_window else [])+self.popup_windows:win.close()
