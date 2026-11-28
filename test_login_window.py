"""Native popup/session regression using local fixtures, without account credentials."""
import threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from unittest.mock import patch
from app import QApplication,QMainWindow,QWebEngineView,QWebEngineProfile,QWebEnginePage,QTimer,QUrl,route_browser_popup
import session

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=='/frame':html='<button id="signin" onclick="window.open(\'/signin\',\'_blank\')">Sign in</button>'
        elif self.path=='/signin':html='<script>document.cookie="studio_fixture=signed-in; path=/"</script><p>Local sign-in fixture</p>'
        else:html='<iframe src="/frame"></iframe><script>window.onYouTubeSessionUpdated=()=>window.sessionReturned=true;</script>'
        self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(html.encode())
server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
app=QApplication([]);parent=QMainWindow();view=QWebEngineView();parent.setCentralWidget(view)
profile=QWebEngineProfile(parent);view.setPage(QWebEnginePage(profile,view));manager=session.YouTubeSession(profile,parent,None)
manager.returned.connect(lambda:view.page().runJavaScript('onYouTubeSessionUpdated()'))
external=[];results={};timer=QTimer();clicked=False;closed=False
def poll():
    global clicked,closed
    if not clicked:
        clicked=True;view.page().runJavaScript('document.querySelector("iframe").contentDocument.querySelector("#signin").click()')
    if manager.popup_windows and not closed:
        win=manager.popup_windows[0]
        if win.web_view.url().path()=='/signin':
            def check(value):
                global closed
                if not value or closed:return
                results['same_profile']=win.web_view.page().profile() is profile
                results['no_bridge']=win.web_view.page().webChannel() is None
                closed=True;win.close()
            win.web_view.page().runJavaScript('document.cookie.includes("studio_fixture=signed-in")',check)
    if closed:
        def finish(value):
            if value:results['shared_cookie_and_return']=True;app.quit()
        view.page().runJavaScript('!!window.sessionReturned && document.cookie.includes("studio_fixture=signed-in")',finish)
with patch.object(session,'is_youtube_session_url',side_effect=lambda url:QUrl(url).host()=='127.0.0.1'),patch('app.QDesktopServices.openUrl',side_effect=lambda url:external.append(url)):
    view.page().newWindowRequested.connect(lambda request:route_browser_popup(request,manager))
    view.load(QUrl(f'http://127.0.0.1:{server.server_port}/'))
    view.loadFinished.connect(lambda ok:timer.start(500) if ok else None);timer.timeout.connect(poll)
    parent.show();QTimer.singleShot(15000,app.quit);app.exec()
timer.stop();manager.close_all();parent.close();server.shutdown()
assert results=={'same_profile':True,'no_bridge':True,'shared_cookie_and_return':True},results
assert not external,external
print('PASS: iframe Sign in opens inside the app; cookie/profile shared; remote page has no workbook bridge; Return refreshes the player; external browser never opened.',flush=True)
