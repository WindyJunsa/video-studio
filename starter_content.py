"""Install prepared examples once without overwriting a learner's own work."""
import copy
import json
from studio_paths import ROOT

REVISION = 'prepared-starters-2026-11-28-v1'


def install_starters(data):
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
