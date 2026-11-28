"""Two-process persistence probe using a synthetic cookie on a reserved test domain."""
import sys
from pathlib import Path
from app import QApplication,QWebEngineProfile,QWebEnginePage,QTimer,QUrl
from PySide6.QtNetwork import QNetworkCookie
from PySide6.QtCore import QDateTime
app=QApplication([]);profile=QWebEngineProfile('persistence-test',app)
profile.setPersistentStoragePath(str(Path(__file__).parent/'data/profile-test'))
profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
found=[]
def seen(cookie):
    if bytes(cookie.name())==b'studio_test' and cookie.domain().lstrip('.')=='session-test.invalid':found.append(True)
store=profile.cookieStore();store.cookieAdded.connect(seen)
page=QWebEnginePage(profile)
page.setHtml('<html><body>Session persistence test</body></html>',QUrl('https://session-test.invalid/'))
QTimer.singleShot(3000,lambda:page.runJavaScript('document.cookie.includes("studio_test=synthetic-no-credentials")',lambda value:found.append(True) if value else None))
if '--write' in sys.argv:
    cookie=QNetworkCookie(b'studio_test',b'synthetic-no-credentials');cookie.setDomain('session-test.invalid');cookie.setPath('/');cookie.setExpirationDate(QDateTime.currentDateTimeUtc().addDays(30))
    QTimer.singleShot(1000,lambda:profile.cookieStore().setCookie(cookie,QUrl('https://session-test.invalid/')))
else:QTimer.singleShot(1000,profile.cookieStore().loadAllCookies)
def finish():
    print('PASS: synthetic session cookie '+('written' if '--write' in sys.argv else 'restored in a new process') if found else 'FAIL: session cookie not found',flush=True)
    page.deleteLater();QTimer.singleShot(150,profile.deleteLater);QTimer.singleShot(400,app.quit)
QTimer.singleShot(5000,finish);app.exec()
sys.exit(0 if found else 1)
