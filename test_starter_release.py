import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QCoreApplication
import app as studio
from starter_content import install_starters


class StarterReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QCoreApplication.instance() or QCoreApplication([])

    def test_new_user_has_exact_prepared_starters_and_other_episodes_blank(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(studio, 'STATE', Path(directory)/'library.json'):
            bridge = studio.Bridge(None)
            starters = json.loads((studio.ROOT/'starter-lessons.json').read_text(encoding='utf-8'))
            for expected in starters['episodes']:
                actual = bridge.episode(expected['id'])
                self.assertEqual(actual['cues'], expected['cues'])
                self.assertEqual(actual.get('workbook'), expected.get('workbook'))
                self.assertEqual(actual['preparationState'], 'ready')
                self.assertEqual(actual['answers'], {})
            for number in (2, 3, 4):
                self.assertEqual(bridge.episode(f'banakum-s1e{number}')['cues'], [])
            self.assertEqual(bridge.data.get('learningView', {}).get('language', 'hy'), 'hy')

    def test_upgrade_preserves_edits_answers_preferences_and_other_episodes(self):
        starters = json.loads((studio.ROOT/'starter-lessons.json').read_text(encoding='utf-8'))
        edited = copy.deepcopy(starters['episodes'][0]); edited['cues'][0]['hy'] = 'User correction'
        blank = copy.deepcopy(starters['episodes'][1]); blank['cues'] = []; blank['answers'] = {'note': 'keep'}
        data = {'episodes': [edited, blank, {'id': 'mine', 'cues': ['keep']}], 'learningView': {'language': 'en'}}
        install_starters(data)
        self.assertEqual(edited['cues'][0]['hy'], 'User correction')
        self.assertEqual(blank['answers'], {'note': 'keep'})
        self.assertEqual(len(blank['cues']), 359)
        self.assertEqual(data['learningView']['language'], 'en')
        self.assertEqual(next(ep for ep in data['episodes'] if ep['id']=='mine')['cues'], ['keep'])
        blank['cues'] = []
        self.assertFalse(install_starters(data))
        self.assertEqual(blank['cues'], [])

    def test_tutu_scenes_on_upgrade(self):
        import pipeline
        import starter_content
        data={'episodes':[{'id':'mine','language':'zh','answers':{'note':'keep'}}],
              'appliedUpdates':[starter_content.REVISION],
              'learningView':{'language':'zh','episodes':{'zh':'mine'}}}
        self.assertTrue(install_starters(data))
        self.assertEqual(data['learningView']['episodes']['zh'],'mine')
        self.assertEqual(data['episodes'][-1]['answers']['note'],'keep')
        self.assertEqual([e['id'] for e in data['episodes'][:3]],['tutu-01','tutu-02','tutu-03'])
        for ep in data['episodes'][:3]:
            cues=ep['cues']
            self.assertEqual(ep['workbookFingerprint'],pipeline.fingerprint(cues))
            self.assertEqual(ep['scene'],dict(start=cues[0]['start'],end=cues[-1]['end']))
            self.assertTrue(all(c['start']<c['end'] for c in cues))
            self.assertTrue(all(a['end']<=b['start'] for a,b in zip(cues,cues[1:])))
            pipeline.validate_unit(ep['workbook'],len(cues),minimum_words=10)
            pipeline.validate_chinese({'rows':[dict(c,index=i) for i,c in enumerate(cues)]},cues,list(range(len(cues))))
            self.assertTrue(all(c['publisherPinyin'] and c['hy']==pipeline.simplified(c['hy']) for c in cues))
        data['episodes'][0]['answers']['note']='kept'
        self.assertFalse(install_starters(data))
        self.assertEqual(len(data['episodes']),4)
        self.assertEqual(data['episodes'][0]['answers']['note'],'kept')

    def test_tutu_upgrade_preserves_picture_answers(self):
        data={'episodes':[dict(id='tutu-01',videoId='JslvsIDoBpc',language='zh',answers={'note':'keep'})],
              'appliedUpdates':['tutu-scenes-v1']}
        install_starters(data)
        self.assertEqual(data['episodes'][0]['videoId'],'duhN1z0StM4')
        self.assertEqual(next(e for e in data['episodes'] if e['id']=='tutu-picture-v1')['answers']['note'],'keep')

    def test_new_english_video_keeps_the_textbook_separate(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(studio, 'STATE', Path(directory)/'library.json'):
            bridge = studio.Bridge(None)
            with patch.object(bridge, 'prepareEpisode') as prepare:
                bridge.add('v50Ac2XEBRA', 'My English video', 'en')
            ep = bridge.data['episodes'][-1]
            self.assertEqual(ep['language'], 'en')
            self.assertNotIn('textbookUnit', ep)
            self.assertEqual(len(bridge.episode('english-friends-unit-4')['cues']), 359)
            prepare.assert_called_once_with(ep['id'])
            bridge.selectLearningEpisode(ep['id']); bridge.flush()
            restored = studio.Bridge(None)
            self.assertEqual(restored.data['learningView']['language'], 'en')
            self.assertEqual(restored.data['learningView']['episodes']['en'], ep['id'])

    def test_status_patch_does_not_resend_transcripts(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(studio, 'STATE', Path(directory)/'library.json'):
            bridge = studio.Bridge(None); patches = []; full = []
            bridge.episodeChanged.connect(lambda value: patches.append(json.loads(value)))
            bridge.changed.connect(full.append)
            bridge.episode('banakum-s1e1')['status'] = 'Updated status'
            bridge.commit('banakum-s1e1'); bridge.flush()
            self.assertEqual(patches[0]['changes'], {'status': 'Updated status'})
            self.assertFalse(full)
            self.assertLess(len(json.dumps(patches[0])), 200)


if __name__ == '__main__':
    unittest.main()
