import json,re,html,os
from pathlib import Path

def timestamp(s):
    parts=s.replace(',','.').split(':')
    return sum(float(v)*60**i for i,v in enumerate(reversed(parts)))

def parse_captions(text,*,preserve_lines=False):
    text=text.lstrip('\ufeff').replace('\r','')
    if text.lstrip().startswith('{'):
        obj=json.loads(text)
        if 'events' in obj:
            rows=[{'start':e['tStartMs']/1000,'end':(e['tStartMs']+e.get('dDurationMs',2000))/1000,'hy':''.join(s.get('utf8','') for s in e.get('segs',[])).strip()} for e in obj['events'] if 'segs' in e]
        else:rows=obj.get('cues',[])
    else:
        rows=[]
        for block in re.split(r'\n\s*\n',text):
            lines=block.splitlines()
            for i,line in enumerate(lines):
                m=re.match(r'([\d:.,]+)\s*-->\s*([\d:.,]+)',line)
                if m:
                    body=html.unescape(re.sub('<[^>]+>','',('\n' if preserve_lines else ' ').join(lines[i+1:])))
                    rows.append({'start':timestamp(m[1]),'end':timestamp(m[2]),'hy':body});break
    result=[]
    for row in rows:
        start,end=float(row['start']),float(row['end'])
        if start<0 or end<=start or end>864000:raise ValueError('Invalid subtitle timing')
        hy=str(row.get('hy','')).strip()
        if hy:result.append({'start':start,'end':end,'hy':hy,'en':str(row.get('en',''))})
    if not result:raise ValueError('No timed subtitle lines found. Import SRT, VTT or cue JSON.')
    return sorted(result,key=lambda x:x['start'])

def align_english(cues,english):
    for cue in cues:
        hits=[e for e in english if min(cue['end'],e['end'])>max(cue['start'],e['start'])]
        cue['en']=' '.join(dict.fromkeys(e.get('hy',e.get('text','')) for e in hits))
    return cues

def save_json(path,obj,compact=False):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=None if compact else 2),encoding='utf-8');os.replace(tmp,path)

def video_id(url):
    from urllib.parse import urlparse,parse_qs
    if re.fullmatch(r'[A-Za-z0-9_-]{11}',url):return url
    u=urlparse(url);host=(u.hostname or '').lower()
    if host in ('youtube.com','www.youtube.com','m.youtube.com'):
        candidate=parse_qs(u.query).get('v',[''])[0] or (u.path.split('/')[-1] if u.path.startswith(('/embed/','/shorts/')) else '')
    elif host=='youtu.be':candidate=u.path.strip('/')
    else:raise ValueError('Use a YouTube video URL.')
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}',candidate):raise ValueError('Invalid YouTube video ID.')
    return candidate
