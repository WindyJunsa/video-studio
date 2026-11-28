import unittest,tempfile,time,json
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QCoreApplication
import app as studio

class BridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.application=QCoreApplication.instance() or QCoreApplication([])
    def wait_jobs(self,b):
        deadline=time.monotonic()+5
        while (b.jobs or b.queue) and time.monotonic()<deadline:
            self.application.processEvents();time.sleep(.01)
        self.application.processEvents();self.assertFalse(b.jobs);self.assertFalse(b.queue)
    def test_add_automatically_prepares_and_queues(self):
        seen=[]
        def fake(ep,proxy,log,checkpoint,cancel):
            seen.append(ep['id']);checkpoint({'cues':[{'start':0,'end':1,'hy':'Բարև','en':'Hello'}]})
            return {'preparationState':'ready','status':'Test ready'}
        with tempfile.TemporaryDirectory() as d,patch.object(studio,'STATE',Path(d)/'library.json'),patch.object(studio,'prepare',fake):
            b=studio.Bridge(None);b.add('https://www.youtube.com/watch?v=yogir3sXMJw','Test one');b.add('https://www.youtube.com/watch?v=v50Ac2XEBRA','Test two');self.wait_jobs(b)
            self.assertEqual(len(seen),2)
            saved=json.loads(studio.STATE.read_text(encoding='utf-8'))['episodes'][-2:]
            self.assertTrue(all(e['preparationState']=='ready' and e['cues'] for e in saved))
    def test_diagnostic_preview_never_overwrites_library(self):
        with tempfile.TemporaryDirectory() as d,patch.object(studio,'STATE',Path(d)/'library.json'):
            original={'version':1,'episodes':[{'id':'personal','title':'Personal episode','cues':[],'answers':{'note':'Keep me'}}]}
            studio.save_json(studio.STATE,original)
            b=studio.Bridge(None,read_only=True)
            b.data={'episodes':[{'id':'preview','cues':[],'answers':{}}]}
            b.commit();b.answer('preview','note','Diagnostic answer');b.flush()
            self.assertEqual(json.loads(studio.STATE.read_text(encoding='utf-8')),original)
    def test_failure_retains_checkpoint(self):
        def fake(ep,proxy,log,checkpoint,cancel):
            checkpoint({'cues':[{'start':0,'end':1,'hy':'Բարև','en':''}]});raise RuntimeError('Synthetic failure')
        with tempfile.TemporaryDirectory() as d,patch.object(studio,'STATE',Path(d)/'library.json'),patch.object(studio,'prepare',fake):
            b=studio.Bridge(None);b.add('yogir3sXMJw','Test failure');self.wait_jobs(b)
            ep=b.data['episodes'][-1];self.assertEqual(ep['preparationState'],'failed');self.assertEqual(len(ep['cues']),1)
    def test_verification_failure_is_needs_action(self):
        def fake(ep,proxy,log,checkpoint,cancel):
            checkpoint({'youtubeVerificationRequired':True});raise RuntimeError('ACTION_REQUIRED: Check this video in the app.')
        with tempfile.TemporaryDirectory() as d,patch.object(studio,'STATE',Path(d)/'library.json'),patch.object(studio,'prepare',fake):
            b=studio.Bridge(None);b.add('v50Ac2XEBRA','Test');self.wait_jobs(b)
            ep=b.data['episodes'][-1];self.assertEqual(ep['preparationState'],'needs-action')
            self.assertTrue(ep['youtubeVerificationRequired']);self.assertEqual(ep['status'],'Check this video in the app.')
    def test_english_auto_prepare_exposes_verification_recovery(self):
        def fake(*args,**kwargs):raise RuntimeError('ACTION_REQUIRED: YouTube blocked this download for verification.')
        with tempfile.TemporaryDirectory() as d,patch.object(studio,'STATE',Path(d)/'library.json'),patch.object(studio,'prepare_english',fake):
            b=studio.Bridge(None);b.downloadSubtitles('english-friends-unit-4');self.wait_jobs(b)
            ep=b.episode('english-friends-unit-4')
            self.assertEqual(ep['preparationState'],'needs-action');self.assertTrue(ep['youtubeVerificationRequired'])
    def test_return_retries_once(self):
        with tempfile.TemporaryDirectory() as d,patch.object(studio,'STATE',Path(d)/'library.json'):
            b=studio.Bridge(None);b.youtube_retry_id='synthetic'
            with patch.object(b,'prepareEpisode') as prepare:
                b.resumeYouTubePreparation();b.resumeYouTubePreparation()
                prepare.assert_called_once_with('synthetic')
    def test_progress_is_delivered_separately_and_completion_is_saved(self):
        from preparation_progress import report
        def fake(ep,proxy,log,checkpoint,cancel):
            report(log,'asr','Transcribing',0,100,'seconds')
            report(log,'asr','Transcribing',50,100,'seconds')
            return {'preparationState':'ready','status':'Ready'}
        with tempfile.TemporaryDirectory() as d,patch.object(studio,'STATE',Path(d)/'library.json'),patch.object(studio,'prepare',fake):
            b=studio.Bridge(None);events=[];b.preparationProgress.connect(lambda s:events.append(json.loads(s)))
            b.add('v50Ac2XEBRA','Test');self.wait_jobs(b)
            self.assertEqual(events[1]['progress']['percent'],50)
            self.assertEqual(events[-1]['progress']['state'],'ready')
            saved=json.loads(studio.STATE.read_text(encoding='utf-8'))['episodes'][-1]['preparationProgress']
            self.assertEqual(saved['percent'],100);self.assertIsNone(saved['etaSeconds'])
if __name__=='__main__':unittest.main()
