import unittest,copy,json,threading,tempfile,time
from pathlib import Path
from unittest.mock import patch
import pipeline as p

class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.cues=[{'start':0,'end':2,'hy':'Բարև՛, ինչպե՞ս ես։','en':''}]
        self.rows={'rows':[{'index':0,'en':'Hello, how are you?','words':[{'surface':t,'lemma':t,'meaning':'Test meaning'} for t in p.tokens(self.cues[0]['hy'])]}],'summary':'Synthetic fixture'}
        self.unit={'summary':'Synthetic','prediction':'Predict','culture':'Language','level':'A1','words':[{'hy':t,'en':'test','example':'example','cueIndex':0} for t in p.tokens(self.cues[0]['hy'])],'details':[{'prompt':'Question','answer':'Answer','evidence':[0]}],'inference':[{'prompt':'Question','answer':'Answer','evidence':[0]}],'grammar':[{'prompt':'Question','answer':'Answer','evidence':[0]}],'sequence':[{'event':'Greeting','cueIndex':0}],'dictation':[0],'shadow':[0],'rewrite':'Write a greeting'}
    def test_armenian_punctuation(self):
        self.assertEqual(p.tokens('ինչպե՞ս ես։ Բարև՛'),['ինչպե՞ս','ես','Բարև՛']);self.assertEqual(p.normalize('ԵՒ'),'և')
    def test_missing_gloss_rejected(self):
        self.rows['rows'][0]['words'].pop()
        with self.assertRaises(ValueError):p.validate_rows(self.rows,self.cues,[0])
    def test_duplicate_row_rejected(self):
        self.rows['rows']*=2
        with self.assertRaises(ValueError):p.validate_rows(self.rows,self.cues,[0])
    def test_missing_meaning_is_repaired_before_caching(self):
        broken=copy.deepcopy(self.rows);broken['rows'][0]['words'].pop()
        with tempfile.TemporaryDirectory() as d,patch.object(p,'codex_json',side_effect=[broken,self.rows]) as call:
            result=p.translate_batch(self.cues,[0],Path(d),Path(d)/'cache.json',lambda _:None,threading.Event())
            self.assertEqual(call.call_count,2);p.validate_rows(result,self.cues,[0])
            self.assertTrue((Path(d)/'cache.json').exists())
    def test_incomplete_gloss_repairs_mark_unknowns_explicitly(self):
        broken=copy.deepcopy(self.rows);broken['rows'][0]['words']=[]
        with tempfile.TemporaryDirectory() as d,patch.object(p,'codex_json',return_value=broken) as call:
            result=p.translate_batch(self.cues,[0],Path(d),Path(d)/'cache.json',lambda _:None,threading.Event())
            self.assertEqual(call.call_count,3);self.assertTrue((Path(d)/'cache.json').exists())
            self.assertTrue(all(w['uncertain'] for w in result['rows'][0]['words']));p.validate_rows(result,self.cues,[0])
    def test_music_annotation_gets_label_not_invented_dialogue(self):
        cues=[{'hy':'[երաժշտություն]','start':0,'end':2}]
        rows={'rows':[{'index':0,'en':'[music]','words':[]}]}
        p.complete_sound_labels(rows,cues);p.validate_rows(rows,cues,[0])
        self.assertEqual(rows['rows'][0]['words'][0]['meaning'],'music (subtitle sound label)')
        p.complete_sound_labels(rows,cues);self.assertEqual(len(rows['rows'][0]['words']),1)
    def test_unsupplied_evidence_rejected(self):
        self.unit['words'][0]['cueIndex']=1
        with self.assertRaises(ValueError):p.validate_unit(self.unit,2,{0},3)
    def test_resume_keeps_completed_translation(self):
        updates=[];ep={'id':'synthetic-test','title':'Synthetic test','cues':self.cues}
        with tempfile.TemporaryDirectory() as d,patch.object(p,'DATA',Path(d)):
            with patch.object(p,'codex_json',side_effect=[self.rows,RuntimeError('Simulated interruption')]):
                with self.assertRaises(RuntimeError):p.prepare(copy.deepcopy(ep),'',lambda _:None,updates.append,threading.Event())
            self.assertTrue(updates[-1]['cues'][0]['words'])
            with patch.object(p,'codex_json',return_value=self.unit) as call:
                result=p.prepare(copy.deepcopy(ep),'',lambda _:None,updates.append,threading.Event())
                self.assertEqual(call.call_count,1);self.assertEqual(result['preparationState'],'ready')
    def test_changed_transcript_changes_cache_key(self):
        other=copy.deepcopy(self.cues);other[0]['hy']+=' Այո։'
        self.assertNotEqual(p.fingerprint(other),p.fingerprint(self.cues))
    def test_bounded_parallel_batches_keep_order_and_edits(self):
        cues=[dict(self.cues[0],start=i*2,end=i*2+2) for i in range(49)]
        cues[0].update(en='Personal correction',enEdited=True)
        counts={'active':0,'peak':0};lock=threading.Lock();updates=[]
        def batch(cues,indices,*args):
            with lock:counts['active']+=1;counts['peak']=max(counts['peak'],counts['active'])
            time.sleep(.06 if indices[0]==0 else .02)
            with lock:counts['active']-=1
            return {'rows':[dict(copy.deepcopy(self.rows['rows'][0]),index=i) for i in indices],'summary':str(indices[0])}
        unit=copy.deepcopy(self.unit);unit['sequence']=[{'event':str(i),'cueIndex':i} for i in range(3)]
        with tempfile.TemporaryDirectory() as d,patch.object(p,'DATA',Path(d)),patch.object(p,'translate_batch',side_effect=batch),patch.object(p,'codex_json',return_value=unit) as generation:
            result=p.prepare({'id':'parallel-test','title':'Synthetic','cues':cues},'',lambda _:None,updates.append,threading.Event())
            self.assertEqual(counts['peak'],2);self.assertEqual(result['cues'][0]['en'],'Personal correction')
            self.assertIn('BATCH_SUMMARIES=["0", "24", "48"]',generation.call_args.args[0])
            self.assertTrue(updates[-1]['status'].startswith('Translated 49/49'))
    def test_website_captions_automatically_reach_unit_generation(self):
        ep={'id':'website-fixture','title':'Synthetic website test','videoId':'yogir3sXMJw','cues':[]};updates=[]
        with tempfile.TemporaryDirectory() as d,patch.object(p,'DATA',Path(d)),patch.object(p,'codex_json',side_effect=[self.rows,self.unit]):
            result=p.prepare(ep,'',lambda _:None,updates.append,threading.Event(),website_fetcher=lambda *args:{'cues':self.cues,'captionSource':'Synthetic website fixture'})
            self.assertEqual(result['preparationState'],'ready');self.assertEqual(updates[0]['captionSource'],'Synthetic website fixture')
    def test_verification_retry_skips_failed_websites_and_keeps_fresh_provider(self):
        ep={'id':'retry-fixture','title':'Synthetic','videoId':'synthetic','cues':[],'youtubeVerificationRequired':True}
        provider=lambda cancel:{'cookies':[]};updates=[]
        with tempfile.TemporaryDirectory() as d,patch.object(p,'DATA',Path(d)),patch.object(p,'codex_json',side_effect=[self.rows,self.unit]),patch('youtube_source.retrieve',return_value=(self.cues,{'title':'Synthetic'},'Fixture')) as source:
            result=p.prepare(ep,'',lambda _:None,updates.append,threading.Event(),website_fetcher=lambda *args:self.fail('Should not repeat websites'),session_provider=provider)
            self.assertIs(source.call_args.args[-1],provider)
            self.assertIn({'youtubeVerificationRequired':False},updates)
            self.assertEqual(result['preparationState'],'ready')
    def test_website_outage_does_not_stop_audio_fallback(self):
        ep={'id':'outage-fixture','title':'Synthetic','videoId':'synthetic','cues':[]}
        def broken(*args):raise RuntimeError('Synthetic website outage')
        with tempfile.TemporaryDirectory() as d,patch.object(p,'DATA',Path(d)),patch.object(p,'codex_json',side_effect=[self.rows,self.unit]),patch('subtitle_sources.discover_amara',return_value={}),patch('youtube_source.retrieve',return_value=(self.cues,{'title':'Synthetic'},'Whisper Armenian ASR draft')) as source:
            result=p.prepare(ep,'',lambda _:None,lambda _:None,threading.Event(),website_fetcher=broken)
            self.assertEqual(source.call_count,1);self.assertEqual(result['preparationState'],'ready')
if __name__=='__main__':unittest.main()
