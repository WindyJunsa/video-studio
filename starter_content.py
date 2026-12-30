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

    installed=False
    cartoon_revision='tutu-scenes-v2'
    if cartoon_revision not in data.get('appliedUpdates',[]):
        lessons=json.loads((ROOT/'tutu-lessons.json').read_text(encoding='utf-8'))['episodes']
        # Keep the former picture lesson, including any personal answers,
        # under its own ID when upgrading from version 1.1.6.
        for old in data['episodes']:
            if old['id']=='tutu-01' and old.get('videoId')=='JslvsIDoBpc':
                old['id']='tutu-picture-v1'
                old['title']='Extra · Who’s in the picture?'
                old['status']='Archived scene. The YouTube player may be unavailable for this video.'
        existing_ids={ep['id'] for ep in data['episodes']}
        first_zh=next(i for i,ep in enumerate(data['episodes']) if ep.get('language')=='zh')
        data['episodes'][first_zh:first_zh]=[ep for ep in lessons if ep['id'] not in existing_ids]
        data.setdefault('appliedUpdates',[]).append(cartoon_revision)
        installed=True
    if REVISION in data.get('appliedUpdates', []):
        return installed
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
