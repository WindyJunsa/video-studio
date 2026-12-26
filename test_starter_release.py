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
