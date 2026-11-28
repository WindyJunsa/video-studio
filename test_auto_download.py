"""Native download integration using original synthetic captions, not a real episode."""
import json,tempfile,urllib.parse
from pathlib import Path
from app import QApplication,QMainWindow,QTimer,QUrl,Worker
import auto_subtitles as module
app=QApplication([]);parent=QMainWindow();temporary=tempfile.TemporaryDirectory()
hy='1\n00:00:00,000 --> 00:00:02,000\nԲարև, ինչպե՞ս ես։\n\n2\n00:00:02,000 --> 00:00:04,000\nԼավ եմ։\n'
en='1\n00:00:00,000 --> 00:00:02,000\nHello, how are you?\n\n2\n00:00:02,000 --> 00:00:04,000\nI am well.\n'
rows=''.join('<div>'+language+' <a download="fixture.'+code+'.srt" href="data:application/x-subrip;charset=utf-8,'+urllib.parse.quote(body)+'">SRT</a></div>' for language,code,body in [('Armenian','hy',hy),('English','en',en)])
html='<html><body><input name="url"><button onclick=\'document.body.innerHTML='+json.dumps(rows)+'\'>file_download</button></body></html>'
class FixtureService(module.AutoSubtitleService):
    def next_provider(self):
        super().next_provider()
        if self.current and self.window:
            self.view.stop();self.view.setHtml(html,QUrl('https://downsub.com/'))
module.PROVIDERS=[('Synthetic fixture','https://downsub.com/')]
service=FixtureService(parent,temporary.name);result={}
worker=Worker(lambda log,checkpoint,cancel:service.fetch({'id':'fixture','videoId':'yogir3sXMJw'},log,cancel))
worker.progress.connect(lambda text:print(text,flush=True));worker.done.connect(lambda raw:result.update(json.loads(raw)));worker.failed.connect(lambda error:result.update(error=error));worker.finished.connect(app.quit)
QTimer.singleShot(0,worker.start);app.exec();worker.wait()
assert len(result.get('cues',[]))==2,result
assert len(result.get('externalEnglish',[]))==2,result
assert (Path(temporary.name)/'preparation/fixture/web-captions.json').exists()
print('PASS: native automatic form submission, two actual SRT downloads, Armenian validation, English separation and caption cache.')
temporary.cleanup()
