"""One-time, user-requested watchlist change; future imports remain untouched."""
import copy

REVISION='banakum-watchlist-2026-11-28'
EPISODES=[(1,'qrgWVmAlIRQ'),(2,'LB9jTIj_NaI'),(3,'D6JbwjDptY0'),(4,'4IOXOPuXafY')]

def update_watchlist(data):
    if REVISION in data.get('appliedUpdates',[]):return False
    old=data.get('episodes',[])
    kept=[e for e in old if e.get('language','hy')!='hy' or 'banakum' in (e.get('id','')+' '+e.get('series','')+' '+e.get('title','')).lower() or 'Բանակում' in e.get('title','')]
    removed=[e for e in old if e not in kept]
    # Recovery copies do not appear in the active watchlist.
    if removed:data.setdefault('removedEpisodeBackups',[]).append({'update':REVISION,'episodes':copy.deepcopy(removed)})
    for number,video in EPISODES:
        if any(e.get('videoId')==video for e in kept):continue
        kept.append({'id':f'banakum-s1e{number}','videoId':video,'language':'hy',
            'title':f'Banakum · Season 1, Episode {number}','series':'Բանակում / Banakum',
            'channel':'SHANT TV Armenia','genre':'Military comedy / drama',
            'sourceUrl':'https://www.youtube.com/watch?v='+video,
            'sourceVerified':'2026-11-28 · YouTube oEmbed title and official SHANT TV Armenia channel',
            'cues':[],'answers':{},'preparationState':'idle',
            'status':'Episode added. Auto prepare downloads subtitles or transcribes audio, then builds the learning unit.',
            'learningNote':'Colloquial Eastern Armenian. Subtitles and workbook are prepared from this episode’s audio, not copied from another episode.'})
    armenian=[e for e in kept if e.get('language','hy')=='hy']
    armenian.sort(key=lambda e:next((n for n,v in EPISODES if v==e.get('videoId')),999))
    data['episodes']=armenian+[e for e in kept if e.get('language','hy')!='hy']
    selected=data.get('learningView',{}).get('episodes',{})
    if selected.get('hy') not in {e['id'] for e in armenian}:selected['hy']=armenian[0]['id']
    data.setdefault('appliedUpdates',[]).append(REVISION)
    return True
