import copy,unittest
from library_updates import update_watchlist

class WatchlistTests(unittest.TestCase):
    def test_requested_cleanup_preserves_banakum_and_english(self):
        first={'id':'banakum-s1e1','videoId':'qrgWVmAlIRQ','cues':[{'hy':'keep'}],'answers':{'a':'keep'}}
        english={'id':'english','language':'en','answers':{'b':'keep'}}
        other={'id':'other','answers':{'c':'recover'}}
        data={'episodes':[first,other,english],'learningView':{'language':'hy','episodes':{'hy':'other'}}}
        update_watchlist(data)
        self.assertEqual([e['id'] for e in data['episodes']],['banakum-s1e1','banakum-s1e2','banakum-s1e3','banakum-s1e4','english'])
        self.assertIs(data['episodes'][0],first);self.assertIs(data['episodes'][-1],english)
        self.assertEqual(data['removedEpisodeBackups'][0]['episodes'][0],other)
        self.assertEqual(data['learningView']['episodes']['hy'],'banakum-s1e1')
        self.assertTrue(all(not e['cues'] and e['preparationState']=='idle' for e in data['episodes'][1:4]))
    def test_update_does_not_remove_future_imports_or_duplicate_episodes(self):
        data={'episodes':[]};update_watchlist(data);data['episodes'].append({'id':'future'})
        before=copy.deepcopy(data);self.assertFalse(update_watchlist(data));self.assertEqual(data,before)
    def test_existing_prepared_episode_is_not_replaced(self):
        prepared={'id':'custom-ban','title':'Banakum 2','videoId':'LB9jTIj_NaI','cues':[1],'answers':{'mine':'kept'}}
        data={'episodes':[prepared]};update_watchlist(data)
        self.assertIs(data['episodes'][1],prepared)

if __name__=='__main__':unittest.main()
