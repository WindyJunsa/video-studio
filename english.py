"""English pilot unit: plain captions, with the supplied textbook kept intact."""
import json
from pathlib import Path
from preparation_progress import report

from studio_paths import ROOT,DATA

def install_unit(data):
    unit=json.loads((ROOT/'english-unit.json').read_text(encoding='utf-8'))
    if not any(e['id']==unit['id'] for e in data['episodes']):
        data['episodes'].append(unit)

def prepare_english(ep,proxy,log,checkpoint,cancel,session_provider=None):
    from youtube_source import retrieve
    from pipeline import transcribe_audio
    work=DATA/'preparation'/ep['id'];work.mkdir(parents=True,exist_ok=True)
    if ep.get('cues'):
        return {'preparationState':'ready','status':'English captions and practice ready.','youtubeVerificationRequired':False}
    if ep.get('localMedia'):
        cues=transcribe_audio(DATA/Path(ep['localMedia']).name,log,cancel,language='en')
        source='Whisper English ASR draft'
    else:
        report(log,'search','Finding original English subtitles')
        cues,meta,source=retrieve(ep,work,proxy,log,cancel,
            lambda path,log,cancel:transcribe_audio(path,log,cancel,language='en'),
            session_provider=session_provider)
    if not cues:raise ValueError('No English speech or subtitles found.')
    value={'cues':cues,'captionSource':source+' · '+ep.get('mediaLabel','English video'),
           'preparationState':'ready','status':'English captions ready. '+('The textbook unit is preserved.' if ep.get('textbookUnit') else 'Transcript-based practice is available.'),
           'youtubeVerificationRequired':False}
    checkpoint(value)
    return value
