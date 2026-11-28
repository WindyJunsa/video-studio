"""Public community subtitle discovery, matched to the exact YouTube URL."""
import json,urllib.request,urllib.parse
from pathlib import Path
from core import parse_captions,save_json

def get_json(url,proxy):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({'http':proxy,'https':proxy} if proxy else {}))
    request=urllib.request.Request(url,headers={'User-Agent':'ArmenianVideoStudio/1.0','Accept':'application/json'})
    with opener.open(request,timeout=15) as f:
        body=f.read(5*1024*1024+1)
        if len(body)>5*1024*1024:raise ValueError('Subtitle response exceeds the size limit.')
    return json.loads(body.decode('utf-8'))

def discover_amara(ep,proxy,log,cancel,work):
    work=Path(work);work.mkdir(parents=True,exist_ok=True)
    cache=work/'amara-result.json'
    # Successful tracks are reusable; empty/error responses are not permanently cached.
    if cache.exists():return json.loads(cache.read_text(encoding='utf-8'))
    log('Checking Amara community subtitles for this exact video…')
    url='https://www.youtube.com/watch?v='+ep['videoId']
    data=get_json('https://amara.org/api/videos/?'+urllib.parse.urlencode({'video_url':url}),proxy)
    result={};sources=[];unavailable=[]
    for video in data.get('objects',[]):
        if cancel.is_set():raise RuntimeError('Subtitle search cancelled.')
        for lang in video.get('languages',[]):
            code=lang.get('code','')
            if code not in ('hy','hy-am','en') or not lang.get('published'):continue
            if code.startswith('hy') and video.get('primary_audio_language_code') not in ('hy','hy-am'):continue
            endpoint='https://amara.org/api/videos/'+urllib.parse.quote(video['id'],safe='')+'/languages/'+code+'/subtitles/?sub_format=srt'
            try:track=get_json(endpoint,proxy)
            except Exception as error:
                unavailable.append({'provider':'Amara','language':code,'title':video.get('title',''),'status':'Listed but download unavailable: '+str(error),'url':'https://amara.org/videos/'+video['id']+'/'})
                continue
            raw=track.get('subtitles','')
            cues=parse_captions(raw)
            filename='amara-'+video['id']+'-'+code+'.srt';(work/filename).write_text(raw,encoding='utf-8')
            sources.append({'provider':'Amara community','language':code,'videoId':ep['videoId'],'url':track.get('site_uri') or 'https://amara.org/videos/'+video['id']+'/'+code+'/', 'file':filename,'notice':'Community subtitles; public availability is not an open-content licence. Check wording and timing.'})
            if code=='en':result['externalEnglish']=cues
            else:result.update(cues=cues,captionSource='Amara community Armenian captions · review wording')
    if sources:result['subtitleSources']=sources;save_json(cache,result)
    if unavailable:result['subtitleSearchResults']=unavailable
    return result
