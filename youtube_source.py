"""YouTube fallback with a fresh app session and authenticated subtitle requests."""
from urllib.parse import urlparse,parse_qs
from pathlib import Path
import json
from core import parse_captions,save_json
from preparation_progress import report
import time
from studio_paths import ROOT,runtime_binary

def needs_verification(message):
    message=str(message).lower().replace('’',"'")
    return any(s in message for s in ("confirm you're not a bot",'login required','login_required','sign in to confirm','cookies are no longer valid'))

def cached_audio(ep,work):
    audio_record=work/'audio-source.json'
    if audio_record.exists():
        try:
            saved=json.loads(audio_record.read_text(encoding='utf-8'));audio=work/Path(saved['file']).name
            if saved.get('videoId')==ep['videoId'] and audio.is_file() and 0<audio.stat().st_size==saved.get('size'):
                return audio,saved['title']
        except (ValueError,KeyError,OSError,TypeError):pass
    return None

def track_key(tracks,language):
    if language=='zh':
        for code in ('zh-hans','zh-cn','zh-sg','zh-hans-cn','zh-hans-orig','zh','zh-orig'):
            for key,values in tracks.items():
                if values and key.lower()==code:return key
    return next((k for k,v in tracks.items() if v and (k==language or k.startswith(language+'-'))),None)

def retrieve(ep,work,proxy,log,cancel,transcribe,session_cookies=None,session_provider=None):
    import yt_dlp
    language=ep.get('language','hy');name={'hy':'Armenian','en':'English','zh':'Chinese'}[language]
    audio_record=work/'audio-source.json'
    cached=cached_audio(ep,work)
    if cached:
        if cancel.is_set():raise RuntimeError('Preparation cancelled.')
        log('Using the saved episode audio for local speech recognition…')
        return transcribe(str(cached[0]),log,cancel),{'title':cached[1]},f'Whisper {name} ASR draft'
    class Messages:
        verification=False
        def debug(self,message):pass
        def warning(self,message):
            if needs_verification(message):self.verification=True
        def error(self,message):
            if needs_verification(message):self.verification=True
    messages=Messages()
    last_update=[0]
    def progress(event):
        if cancel.is_set():raise RuntimeError('Download cancelled.')
        now=time.monotonic()
        if now-last_update[0]<.5 and event.get('status')!='finished':return
        last_update[0]=now
        report(log,'download',f'Downloading audio for {name} transcription',event.get('downloaded_bytes'),
               event.get('total_bytes') or event.get('total_bytes_estimate'),'bytes',event.get('eta'))
    def open_client(audio=False):
        if cancel.is_set():raise RuntimeError('Preparation cancelled.')
        context=session_provider(cancel) if session_provider else {'cookies':session_cookies or []}
        opts={'quiet':True,'socket_timeout':20,'retries':1,'extractor_retries':1,
              'proxy':proxy or None,'js_runtimes':{'node':{'path':str(runtime_binary('node'))} if runtime_binary('node').exists() else {}},'noplaylist':True,
              'progress_hooks':[progress],'logger':messages}
        if context.get('user_agent'):opts['http_headers']={'User-Agent':context['user_agent']}
        if audio:opts.update(format='bestaudio/best',outtmpl=str(work/'audio.%(ext)s'))
        else:opts['ignore_no_formats_error']=True  # Captions don't require playable formats.
        client=yt_dlp.YoutubeDL(opts)
        for cookie in context.get('cookies',[]):
            host=cookie.domain.lstrip('.').lower()
            if (host=='youtube.com' or host.endswith('.youtube.com')) and not cookie.is_expired():
                client.cookiejar.set_cookie(cookie)
        log('Using the refreshed in-app YouTube session.' if len(client.cookiejar) else
            'No saved YouTube cookies are available to the downloader.')
        return client
    url='https://www.youtube.com/watch?v='+ep['videoId']
    try:
        with open_client() as y:
            meta=y.extract_info(url,download=False)
            tracks=meta.get('subtitles') or {};kind='Publisher captions'
            key=track_key(tracks,language)
            if not key:
                tracks={k:[t for t in values if not parse_qs(urlparse(t.get('url','')).query).get('tlang')]
                        for k,values in (meta.get('automatic_captions') or {}).items()}
                kind='YouTube ASR draft'
                key=track_key(tracks,language)
            if key:
                track=next((t for ext in ('json3','vtt','srt') for t in tracks[key] if t.get('ext')==ext),None)
                if track:
                    try:
                        # Same client preserves cookies, headers and proxy for the track.
                        from yt_dlp.networking import Request
                        with y.urlopen(Request(track['url'],headers=track.get('http_headers') or meta.get('http_headers') or {})) as response:
                            text=response.read().decode('utf-8')
                        cues=parse_captions(text,preserve_lines=language=='zh')
                        if cues:
                            (work/('source.'+track['ext'])).write_text(text,encoding='utf-8')
                            return cues,meta,kind
                    except Exception as error:
                        if cancel.is_set() or needs_verification(error):raise
                log(f'The {name} subtitle track could not be retrieved. Trying audio transcription…')
        if messages.verification:raise RuntimeError('Sign in to confirm you are not a bot')
        log(f'No {name} captions. Downloading audio for local ASR…')
        report(log,'download',f'No {name} subtitles found — downloading audio')
        with open_client(audio=True) as y:
            meta=y.extract_info(url,download=True);audio=y.prepare_filename(meta)
        save_json(audio_record,{'videoId':ep['videoId'],'title':meta['title'],'file':Path(audio).name,'size':Path(audio).stat().st_size})
        return transcribe(audio,log,cancel),meta,f'Whisper {name} ASR draft'
    except Exception as error:
        if cancel.is_set():raise RuntimeError('Preparation cancelled.') from None
        if messages.verification or needs_verification(error):
            raise RuntimeError('ACTION_REQUIRED: YouTube blocked this download for verification. '
                'Choose “Check YouTube access · then retry” for this episode. Complete any verification in the app, '
                'then return to retry with the refreshed session. Playback access does not always grant download access. '
                f'If YouTube still blocks it, import {name} SRT/VTT or transcribe a local video/audio file.') from None
        raise
