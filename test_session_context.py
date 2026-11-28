import unittest,threading,time,tempfile,sqlite3
from pathlib import Path
from PySide6.QtCore import QObject,Signal,QCoreApplication
from PySide6.QtNetwork import QNetworkCookie
from session import YouTubeSession,read_app_youtube_cookies

class Store(QObject):
    cookieAdded=Signal(object);cookieRemoved=Signal(object)
    def loadAllCookies(self):
        c=QNetworkCookie(b'synthetic',b'fixture');c.setDomain('.youtube.com');c.setPath('/')
        self.cookieAdded.emit(c)
class Profile:
    def __init__(self):self.store=Store()
    def cookieStore(self):return self.store
    def httpUserAgent(self):return 'Synthetic app browser'
class SessionContextTests(unittest.TestCase):
    def test_saved_fallback_only_reads_live_unencrypted_youtube_records(self):
        with tempfile.TemporaryDirectory() as d:
            c=sqlite3.connect(Path(d)/'Cookies')
            c.execute('CREATE TABLE cookies(host_key,name,value,path,is_secure,is_httponly,expires_utc,has_expires,encrypted_value)')
            future=int((time.time()+11644473600+3600)*1000000)
            rows=[('.youtube.com','valid','synthetic','/',1,1,future,1,b''),
                  ('.google.com','unrelated','synthetic','/',1,1,future,1,b''),
                  ('.youtube.com','expired','synthetic','/',1,1,1,1,b''),
                  ('.youtube.com','encrypted','','/',1,1,future,1,b'synthetic-encrypted'),
                  ('notyoutube.com','lookalike','synthetic','/',1,1,future,1,b'')]
            c.executemany('INSERT INTO cookies VALUES(?,?,?,?,?,?,?,?,?)',rows);c.commit();c.close()
            result=read_app_youtube_cookies(d)
            self.assertEqual([x.name for x in result],['valid']);self.assertTrue(result[0].secure)
    def test_worker_receives_gui_thread_cookie_refresh(self):
        app=QCoreApplication.instance() or QCoreApplication([])
        session=YouTubeSession(Profile(),None,None);session.saved.clear();result=[]
        thread=threading.Thread(target=lambda:result.append(session.download_context(threading.Event())))
        thread.start();deadline=time.monotonic()+5
        while thread.is_alive() and time.monotonic()<deadline:app.processEvents();time.sleep(.01)
        thread.join(2)
        self.assertEqual(len(result),1);self.assertEqual(len(result[0]['cookies']),1)
        self.assertEqual(result[0]['user_agent'],'Synthetic app browser')
        session.deleteLater();app.processEvents()
    def test_empty_qt_cache_preserves_startup_session_snapshot(self):
        from test_youtube_source import cookie
        class EmptyStore(Store):
            def loadAllCookies(self):pass
        profile=Profile();profile.store=EmptyStore()
        app=QCoreApplication.instance() or QCoreApplication([])
        session=YouTubeSession(profile,None,None,initial_cookies=[cookie()]);result=[]
        thread=threading.Thread(target=lambda:result.append(session.download_context(threading.Event())))
        thread.start();deadline=time.monotonic()+5
        while thread.is_alive() and time.monotonic()<deadline:app.processEvents();time.sleep(.01)
        thread.join(2);self.assertEqual(len(result[0]['cookies']),1)
        session.deleteLater();app.processEvents()
if __name__=='__main__':unittest.main()
