import unittest,json
from preparation_progress import ProgressTracker,report,PREFIX

class ProgressTests(unittest.TestCase):
    def setUp(self):
        self.now=0;self.tracker=ProgressTracker(clock=lambda:self.now,wall=lambda:1000+self.now)
    def test_estimate_measured_from_processed_audio_and_elapsed_time(self):
        self.tracker.update({'stage':'asr','completed':0,'total':100})
        self.now=20;p=self.tracker.update({'stage':'asr','completed':25,'total':100})
        self.assertEqual(p['percent'],25);self.assertEqual(p['etaSeconds'],60)
    def test_stage_change_resets_rate_and_unknown_work_stays_indeterminate(self):
        self.tracker.update({'stage':'asr','completed':1,'total':100})
        self.now=20;p=self.tracker.update({'stage':'workbook'})
        self.assertIsNone(p['percent']);self.assertIsNone(p['etaSeconds']);self.assertEqual(p['stageElapsed'],0)
    def test_warmup_zero_and_cached_work_dont_invent_estimates(self):
        p=self.tracker.update({'stage':'asr','completed':0,'total':0});self.assertIsNone(p['percent'])
        self.now=1;p=self.tracker.update({'stage':'translate','completed':24,'total':100});self.assertIsNone(p['etaSeconds'])
        self.now=2;p=self.tracker.update({'stage':'translate','completed':100,'total':100});self.assertEqual(p['etaSeconds'],0)
    def test_download_eta_and_invalid_numbers(self):
        p=self.tracker.update({'stage':'download','completed':4,'total':10,'etaSeconds':8});self.assertEqual(p['etaSeconds'],8)
        p=self.tracker.update({'stage':'download','completed':float('nan'),'total':10,'etaSeconds':float('inf')});self.assertIsNone(p['percent']);self.assertIsNone(p['etaSeconds'])
    def test_event_encoding(self):
        events=[];report(events.append,'asr','Transcribing',3,10,'seconds')
        self.assertEqual(json.loads(events[0][len(PREFIX):])['total'],10)
    def test_transcription_reports_full_audio_duration_and_completion(self):
        import types,threading,sys
        from unittest.mock import patch
        import pipeline
        class Model:
            def __init__(self,*args,**kwargs):pass
            def transcribe(self,*args,**kwargs):return iter([types.SimpleNamespace(start=0,end=4,text='Բարև')]),types.SimpleNamespace(duration=10)
        events=[]
        with patch.dict(sys.modules,{'faster_whisper':types.SimpleNamespace(WhisperModel=Model)}):
            cues=pipeline.transcribe_audio('synthetic',events.append,threading.Event())
        reports=[json.loads(e[len(PREFIX):]) for e in events if e.startswith(PREFIX)]
        self.assertEqual(reports[-2]['completed'],4);self.assertEqual(reports[-1]['total'],10)
        self.assertEqual(reports[-1]['completed'],10);self.assertEqual(len(cues),1)

if __name__=='__main__':unittest.main()
