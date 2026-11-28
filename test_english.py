import unittest,tempfile,json,threading,sys,types
from pathlib import Path
from unittest.mock import patch
from io import BytesIO
from http.cookiejar import CookieJar
from PySide6.QtCore import QCoreApplication
import app as studio
from english import install_unit,prepare_english
from youtube_source import retrieve

class EnglishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.application=QCoreApplication.instance() or QCoreApplication([])
    def test_install_is_idempotent_and_keeps_user_data(self):
        data={'episodes':[{'id':'mine','answers':{'x':'saved'}}]};install_unit(data)
        data['episodes'][-1]['answers']['mine']='kept';install_unit(data)
        self.assertEqual(len(data['episodes']),2);self.assertEqual(data['episodes'][-1]['answers']['mine'],'kept')
        self.assertEqual(data['episodes'][0]['answers'],{'x':'saved'})
    def test_english_subtitle_import_does_not_translate_or_change_book(self):
        with tempfile.TemporaryDirectory() as d,patch.object(studio,'STATE',Path(d)/'library.json'):
            b=studio.Bridge(None);ep=b.episode('english-friends-unit-4');ep['answers']['saved']='keep'
            path=Path(d)/'captions.srt';path.write_text('1\n00:00:00,000 --> 00:00:02,000\nEnglish source line.\n')
            with patch.object(b,'prepareEpisode') as prepare:
                self.assertTrue(b.importSubtitlePath(ep['id'],'en',path));prepare.assert_not_called()
            self.assertEqual(ep['cues'][0]['hy'],'English source line.');self.assertEqual(ep['answers']['saved'],'keep')
            b.editCue(ep['id'],0,'Corrected English.','');self.assertEqual(ep['workbookFingerprint'],'textbook-unit-4-v1')
            b.flush();saved=json.loads(studio.STATE.read_text(encoding='utf-8'));self.assertEqual(saved['episodes'][-1]['cues'][0]['hy'],'Corrected English.')
    def test_changing_media_clears_only_stale_captions(self):
        with tempfile.TemporaryDirectory() as d,patch.object(studio,'STATE',Path(d)/'library.json'):
            b=studio.Bridge(None);ep=b.episode('english-friends-unit-4');ep.update(cues=[{'hy':'old'}],localMedia='old.mp4',answers={'a':'keep'})
            b.setEpisodeVideo(ep['id'],'https://www.youtube.com/watch?v=v50Ac2XEBRA')
            self.assertEqual(ep['cues'],[]);self.assertNotIn('localMedia',ep);self.assertEqual(ep['answers'],{'a':'keep'})
            self.assertEqual(ep['textbookUnit'],'friends-unit-4');b.flush()
    def test_mode_selection_survives_a_new_app_origin(self):
        with tempfile.TemporaryDirectory() as d,patch.object(studio,'STATE',Path(d)/'library.json'):
            b=studio.Bridge(None);b.selectLearningEpisode('english-friends-unit-4');b.flush()
            restored=studio.Bridge(None)
            self.assertEqual(restored.data['learningView'],{'language':'en','episodes':{'en':'english-friends-unit-4'}})
    def test_local_media_preparation_never_fetches_the_sampler(self):
        ep={'id':'english-friends-unit-4','language':'en','localMedia':'media-fixture.mp4','cues':[]}
        with patch('pipeline.transcribe_audio',return_value=[{'hy':'English fixture','start':0,'end':2}]) as asr,patch('youtube_source.retrieve') as fetch:
            result=prepare_english(ep,'',lambda _:None,lambda _:None,threading.Event())
            fetch.assert_not_called();self.assertEqual(asr.call_args.kwargs['language'],'en')
            self.assertEqual(result['preparationState'],'ready')
    def test_retrieve_prefers_english_original_to_translated_track(self):
        requests=[]
        class Client:
            def __init__(self,opts):self.cookiejar=CookieJar()
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def extract_info(self,*args,**kwargs):return {'subtitles':{},'automatic_captions':{'en':[{'ext':'vtt','url':'https://example.test/?lang=hy&tlang=en'}],'en-orig':[{'ext':'vtt','url':'https://example.test/?lang=en'}],'hy':[{'ext':'vtt','url':'https://example.test/?lang=hy'}]}}
            def urlopen(self,req):requests.append(req.url);return BytesIO(b'WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nEnglish fixture\n')
        class Request:
            def __init__(self,url,headers):self.url=url
        with tempfile.TemporaryDirectory() as d,patch.dict(sys.modules,{'yt_dlp':types.SimpleNamespace(YoutubeDL=Client),'yt_dlp.networking':types.SimpleNamespace(Request=Request)}):
            cues,_,_=retrieve({'videoId':'fixture','language':'en'},Path(d),'',lambda _:None,threading.Event(),lambda *a:self.fail('Unexpected ASR'))
        self.assertEqual(requests,['https://example.test/?lang=en']);self.assertEqual(cues[0]['hy'],'English fixture')

if __name__=='__main__':unittest.main()
