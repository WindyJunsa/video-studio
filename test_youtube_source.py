import unittest,tempfile,threading,sys,types
from pathlib import Path
from http.cookiejar import Cookie,CookieJar
from unittest.mock import patch
from io import BytesIO
from youtube_source import retrieve

def cookie(domain='.youtube.com'):
    return Cookie(0,'synthetic','not-a-credential',None,False,domain,True,True,'/',True,True,None,True,None,None,{},False)

class YouTubeSourceTests(unittest.TestCase):
    def run_source(self,metadata,error=None,provider=None):
        self.clients=[];owner=self
        class Request:
            def __init__(self,url,headers):self.url=url;self.headers=headers
        class Client:
            def __init__(self,opts):self.opts=opts;self.cookiejar=CookieJar();self.requests=[];owner.clients.append(self)
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def extract_info(self,url,download):
                if error:raise RuntimeError(error)
                return metadata
            def urlopen(self,request):
                self.requests.append(request)
                return BytesIO('WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nԲարև\n'.encode())
            def prepare_filename(self,meta):
                path=owner.workdir/'synthetic-audio';path.write_bytes(b'fixture');return str(path)
        mods={'yt_dlp':types.SimpleNamespace(YoutubeDL=Client),'yt_dlp.networking':types.SimpleNamespace(Request=Request)}
        with tempfile.TemporaryDirectory() as d,patch.dict(sys.modules,mods):
            self.workdir=Path(d)
            return retrieve({'videoId':'synthetic'},Path(d),'http://127.0.0.1:7897',lambda _:None,
                            threading.Event(),lambda *args:[{'hy':'ASR fixture'}],session_provider=provider)
    def test_track_uses_same_authenticated_client_and_headers(self):
        seen=[]
        def context(cancel):seen.append(True);return {'cookies':[cookie(),cookie('.unrelated.invalid')],'user_agent':'Synthetic browser'}
        cues,_,_=self.run_source({'title':'Fixture','subtitles':{'hy':[{'ext':'vtt','url':'https://www.youtube.com/api/timedtext?lang=hy','http_headers':{'Accept':'text/vtt'}}]}},provider=context)
        self.assertEqual(len(seen),1);self.assertEqual(cues[0]['hy'],'Բարև')
        client=self.clients[0];self.assertEqual(len(client.cookiejar),1)
        self.assertEqual(client.opts['http_headers']['User-Agent'],'Synthetic browser')
        self.assertTrue(client.opts['ignore_no_formats_error'])
        self.assertEqual(client.requests[0].headers['Accept'],'text/vtt')
    def test_audio_refreshes_context_again_and_excludes_translated_tracks(self):
        seen=[]
        def context(cancel):seen.append(True);return {'cookies':[]}
        _,_,kind=self.run_source({'title':'Fixture','automatic_captions':{'hy':[{'ext':'vtt','url':'https://www.youtube.com/api/timedtext?lang=en&tlang=hy'}]}},provider=context)
        self.assertEqual(len(seen),2);self.assertIn('Whisper',kind)
        self.assertNotIn('ignore_no_formats_error',self.clients[1].opts)
    def test_verification_is_actionable_and_does_not_repeat_request(self):
        with self.assertRaisesRegex(RuntimeError,'^ACTION_REQUIRED:'):
            self.run_source({},error='ERROR: Sign in to confirm you’re not a bot')
        self.assertEqual(len(self.clients),1)
    def test_other_errors_are_not_labelled_as_login(self):
        with self.assertRaisesRegex(RuntimeError,'Video unavailable'):
            self.run_source({},error='Video unavailable')
    def test_unusable_armenian_track_falls_back_to_audio(self):
        _,_,kind=self.run_source({'title':'Fixture','subtitles':{'hy':[{'ext':'unsupported','url':'https://www.youtube.com/fixture'}]}})
        self.assertIn('Whisper',kind);self.assertEqual(len(self.clients),2)
    def test_cached_audio_avoids_network_and_keeps_asr_errors(self):
        import json
        with tempfile.TemporaryDirectory() as d,patch.dict(sys.modules,{'yt_dlp':types.SimpleNamespace()}):
            work=Path(d);(work/'audio.webm').write_bytes(b'fixture')
            (work/'audio-source.json').write_text(json.dumps({'videoId':'synthetic','title':'Fixture','file':'audio.webm','size':7}))
            def transcribe(*args):raise OSError('Synthetic decoder failure')
            with self.assertRaisesRegex(OSError,'Synthetic decoder failure'):
                retrieve({'videoId':'synthetic'},work,'',lambda _:None,threading.Event(),transcribe)

if __name__=='__main__':unittest.main()
