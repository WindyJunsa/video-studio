import unittest,tempfile,threading
from pathlib import Path
from unittest.mock import patch
from subtitle_sources import discover_amara

class SourcesTests(unittest.TestCase):
    def test_english_never_becomes_armenian(self):
        listing={'objects':[{'id':'test','primary_audio_language_code':'hy','languages':[{'code':'en','published':True}]}]}
        track={'subtitles':'1\n00:00:01,000 --> 00:00:02,000\nHello\n'}
        with tempfile.TemporaryDirectory() as d,patch('subtitle_sources.get_json',side_effect=[listing,track]):
            result=discover_amara({'videoId':'yogir3sXMJw'},'',lambda _:None,threading.Event(),Path(d))
            self.assertIn('externalEnglish',result);self.assertNotIn('cues',result)
    def test_missing_download_is_not_success(self):
        listing={'objects':[{'id':'test','title':'Test','languages':[{'code':'en','published':True}]}]}
        with tempfile.TemporaryDirectory() as d,patch('subtitle_sources.get_json',side_effect=[listing,RuntimeError('404')]):
            result=discover_amara({'videoId':'yogir3sXMJw'},'',lambda _:None,threading.Event(),Path(d))
            self.assertNotIn('externalEnglish',result);self.assertIn('subtitleSearchResults',result)
            self.assertFalse((Path(d)/'amara-result.json').exists())
if __name__=='__main__':unittest.main()
