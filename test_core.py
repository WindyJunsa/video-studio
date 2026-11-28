import unittest,tempfile,json
from pathlib import Path
from core import parse_captions,align_english,video_id,save_json
class Captions(unittest.TestCase):
 def test_srt(self):
  c=parse_captions('1\n00:00:01,200 --> 00:00:03,000\nԲարև։\n\n2\n00:00:03,000 --> 00:00:05,000\nԻմ անունը Անի է։')
  self.assertEqual(c[0]['start'],1.2);self.assertEqual(len(c),2)
 def test_vtt(self):
  c=parse_captions('WEBVTT\n\n00:01.000 --> 00:02.000 align:start\n<b>Բարև։</b>')
  self.assertEqual(c[0]['hy'],'Բարև։')
 def test_json3(self):
  c=parse_captions(json.dumps({'events':[{'tStartMs':500,'dDurationMs':1000,'segs':[{'utf8':'Բարև։'}]}]}));self.assertEqual(c[0]['end'],1.5)
 def test_alignment(self):
  c=[{'start':0,'end':2},{'start':2,'end':4}];e=[{'start':0,'end':2,'hy':'Hello'},{'start':2,'end':4,'hy':'Goodbye'}]
  self.assertEqual([x['en'] for x in align_english(c,e)],['Hello','Goodbye'])
 def test_bad_timing(self):
  with self.assertRaises(ValueError):parse_captions('1\n00:00:03 --> 00:00:01\nHello')
 def test_url(self):
  self.assertEqual(video_id('https://youtu.be/GM_kIIS6Gx4'),'GM_kIIS6Gx4')
  with self.assertRaises(ValueError):video_id('https://youtube.com.evil.test/watch?v=GM_kIIS6Gx4')
 def test_atomic_save(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'save.json';save_json(p,{'hy':'Բարև'});self.assertEqual(json.loads(p.read_text(encoding='utf-8'))['hy'],'Բարև')
if __name__=='__main__':unittest.main()
