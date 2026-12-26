"""Install prepared examples once without overwriting a learner's own work."""
import copy
import json
from studio_paths import ROOT

REVISION = 'prepared-starters-2026-11-28-v1'


def install_starters(data):
    # Keep an existing learner's video, captions, answers and selection on upgrade.
    if not any(ep.get('language')=='zh' for ep in data['episodes']):
        data['episodes'].insert(next((i for i,e in enumerate(data['episodes']) if e.get('language')=='en'),len(data['episodes'])), {
            'id':'mandarin-intro','language':'zh','videoId':'oaA5N6Wso_o',
            'title':'认识一下 · Introducing yourself','genre':'Beginner Mandarin',
            'channel':'Chinese Comprehensible Input #1',
            'learningNote':'Listen for names, languages and likes. Prepare the video or add your own Mandarin video.',
            'cues':[],'answers':{},'preparationState':'idle','status':'Ready to prepare Chinese subtitles.'})

    if REVISION in data.get('appliedUpdates', []):
        return False
    starters = json.loads((ROOT / 'starter-lessons.json').read_text(encoding='utf-8'))
    for starter in starters['episodes']:
        existing = next((ep for ep in data['episodes'] if ep['id'] == starter['id']), None)
        if existing is None:
            data['episodes'].append(copy.deepcopy(starter))
        elif (not existing.get('cues') and not existing.get('localMedia')
              and existing.get('videoId') == starter['videoId']
              and existing.get('preparationState') not in ('running', 'queued', 'stale')):
            answers = existing.get('answers', {})
            existing.update(copy.deepcopy(starter))
            existing['answers'] = answers
    data.setdefault('appliedUpdates', []).append(REVISION)
    return True
