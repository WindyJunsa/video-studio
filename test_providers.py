import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from PySide6.QtCore import QCoreApplication
import app
import pipeline as p
import providers as api


class ProviderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application=QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.cancel=threading.Event()

    def test_requests_and_responses(self):
        schema=p.obj({'n':p.INT})
        answer='{"n":1}'
        for name, response in {
            'gemini':{'candidates':[{'content':{'parts':[{'text':answer}]}}]},
            'grok':{'output':[{'type':'message','content':[{'type':'output_text','text':answer}]}]},
            'claude':{'content':[{'type':'text','text':answer}]}
        }.items():
            with self.subTest(name=name), patch('urllib.request.build_opener') as mock:
                mock.return_value.open.return_value=io.BytesIO(json.dumps(response).encode())
                provider=api.Provider(name+'-api',None,key='test-only')
                reply=p.generate('Translate.',schema,None,None,self.cancel,provider)
                self.assertEqual(reply,{'n':1})
                req=mock.return_value.open.call_args.args[0]
                self.assertIn(p.TEACHER,req.data.decode())
                self.assertIn('Translate.',req.data.decode())
                self.assertNotIn('test-only',req.full_url+req.data.decode())
                self.assertTrue(any('test-only' in v for v in req.headers.values()))
                manual=Mock(return_value=reply)
                p.generate('Translate.',schema,None,None,self.cancel,api.Provider(name,manual))
                self.assertTrue(manual.call_args.args[1].startswith(p.TEACHER+'\n'))
                self.assertEqual(manual.call_args.args[0],name)
                with self.assertRaisesRegex(RuntimeError,'API key'):
                    api.Provider(name+'-api',None)('system','task',schema,self.cancel)

    def test_bad_reply_and_http_error(self):
        schema=p.obj({'n':p.INT})
        for bad in ['partial','{}','{"n":true}','{"n":1,"x":2}']:
            with self.assertRaises(ValueError):api.parse_reply(bad,schema)
        with patch('urllib.request.build_opener') as mock:
            mock.return_value.open.side_effect=api.urllib.error.HTTPError('url',401,'secret',{},None)
            with self.assertRaisesRegex(RuntimeError,'HTTP 401') as error:
                api.Provider('grok-api',None,key='secret')('sys','task',schema,self.cancel)
            self.assertNotIn('secret',str(error.exception))

    def test_new_video_restore_settings_and_auth(self):
        with patch.object(app,'CONFIG',self.root/'settings.json'),patch.object(app,'STATE',self.root/'library.json'):
            b=app.Bridge(None)
            self.assertFalse(b.setLessonProvider('unknown'))
            self.assertTrue(b.setLessonProvider('gemini-api'))
            with patch.object(app.QInputDialog,'getText',side_effect=[('my-model',True),('test-only',True)]):
                self.assertTrue(b.configureLessonKey())
            self.assertNotIn('test-only',app.CONFIG.read_text()+b.lessonProvider())
            self.assertEqual(b.generationOptions()['provider'].key,'test-only')
            with patch.object(b,'job') as job:
                b.account=Mock(state={'connected':False})
                b.add('v50Ac2XEBRA','我的视频','zh')
                self.assertTrue(job.called)
                self.assertFalse(b.pending_chatgpt)
            ep=b.data['episodes'][-1]
            b.selectLearningEpisode(ep['id'])
            b.flush()
            other=app.Bridge(None)
            self.assertEqual(other.data['learningView']['episodes']['zh'],ep['id'])
            self.assertEqual(other.provider,'gemini-api')
            self.assertFalse(json.loads(other.lessonProvider())['hasKey'])
            self.assertEqual(len([e for e in other.data['episodes'] if e['id']=='mandarin-intro']),1)

    def test_chinese_fallback_and_workbook(self):
        cue={'start':0,'end':1,'hy':'你好，你好！','en':''}
        word={'surface':'你好','lemma':'你好','pinyin':'nǐ hǎo','meaning':'hello'}
        row={'index':0,'words':[word],'en':'Hello, hello!'}
        translated={'rows':[row],'summary':'Greetings'}
        with self.assertRaises(ValueError):p.validate_chinese(translated,[cue],[0])
        row['words'].append(word)
        task={'prompt':'How?','answer':'Greeting','evidence':[0]}
        unit=dict(summary='Meeting',prediction='Who?',culture='Greeting',level='A1',
                  words=[dict(hy='你好',en='hello',example='你好！',cueIndex=0)],
                  details=[task],grammar=[task],inference=[task],sequence=[dict(event='Meeting',cueIndex=0)],
                  shadow=[0],dictation=[0],rewrite='Reply.')
        def retrieve(ep,work,proxy,log,cancel,asr,*args):
            return asr('audio',log,cancel),{'title':'Greeting'},'Whisper Chinese ASR draft'
        manual=Mock(side_effect=[translated,unit])
        ep=dict(id='z',language='zh',cues=[],videoId='v50Ac2XEBRA')
        with patch.object(p,'DATA',self.root),patch('youtube_source.retrieve',retrieve),patch.object(p,'transcribe_audio',return_value=[cue]) as asr:
            result=p.prepare(ep,'',Mock(),Mock(),self.cancel,website_fetcher=self.fail,provider=api.Provider('claude',manual))
            self.assertEqual(asr.call_args.kwargs['language'],'zh')
            self.assertEqual(result['cues'][0]['words'][1]['pinyin'],'nǐ hǎo')
            self.assertEqual(result['preparationState'],'ready')
            self.assertIn('Claude',result['workbook']['sourceNote'])
            self.assertTrue(all(call.args[1].startswith(p.teacher_prompt('zh')) for call in manual.call_args_list))
