"""Public website integration check; never fabricates or imports a video transcript."""
import sys,json
from urllib.parse import urlparse
from app import QApplication,QMainWindow,QNetworkProxy,proxy_address,Worker,QTimer,DATA
from auto_subtitles import AutoSubtitleService
p=urlparse(proxy_address());QNetworkProxy.setApplicationProxy(QNetworkProxy(QNetworkProxy.ProxyType.HttpProxy,p.hostname,p.port))
app=QApplication([]);window=QMainWindow();service=AutoSubtitleService(window,DATA)
ep={'id':'automatic-site-check','videoId':'yogir3sXMJw','title':'Anahit trailer — website integration check','cues':[]}
worker=Worker(lambda log,checkpoint,cancel:service.fetch(ep,log,cancel))
worker.progress.connect(lambda s:print(s,flush=True))
def done(raw):
    result=json.loads(raw);print(json.dumps({'armenianLines':len(result.get('cues',[])),'englishLines':len(result.get('externalEnglish',[])),'attempts':result.get('subtitleSearchResults',[])}),flush=True)
    (DATA/'source-research'/'automatic-site-check.json').write_text(raw,encoding='utf-8')
worker.done.connect(done);worker.failed.connect(lambda s:print(s,flush=True));worker.finished.connect(app.quit)
QTimer.singleShot(0,worker.start);app.exec();worker.wait()
