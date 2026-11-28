"""Explicitly synthetic bridge integration test; never imported as a real episode."""
import json,threading,os
os.environ['HTTP_PROXY']='http://127.0.0.1:7897'
os.environ['HTTPS_PROXY']='http://127.0.0.1:7897'
os.environ['NO_PROXY']='127.0.0.1,localhost'
from pathlib import Path
from pipeline import prepare,save_json
lines=[
'Բարև, Անի։ Այսօր ես գնում եմ գրադարան։ Ուզում եմ մի հետաքրքիր գիրք կարդալ։',
'Բարև, Արամ։ Ես էլ եմ ուզում գալ։ Գրադարանը մեր տնից հեռո՞ւ է։',
'Ոչ, շատ մոտ է։ Կարող ենք ոտքով գնալ։ Ճանապարհին մի փոքր խանութ կա։',
'Լավ, բայց նախ պետք է ջուր և հաց գնել։ Ես արդեն պայուսակ ունեմ։',
'Խանութը բաց է մինչև ժամը ութը։ Հիմա ժամը երեքն է, ժամանակ ունենք։',
'Գրքերից հետո եկ միասին սուրճ խմենք և խոսենք վաղվա ծրագրերի մասին։']
ep={'id':'synthetic-bridge-test','title':'Synthetic integration fixture — a trip to the library (not a video transcript)','cues':[{'start':i*8,'end':i*8+8,'hy':line,'en':''} for i,line in enumerate(lines)]}
def checkpoint(value):save_json(Path('data/preparation/synthetic-bridge-test/checkpoint.json'),value)
result=prepare(ep,'http://127.0.0.1:7897',lambda s:print(s,flush=True),checkpoint,threading.Event())
save_json(Path('data/preparation/synthetic-bridge-test/verified-result.json'),result)
print(json.dumps({'state':result['preparationState'],'cues':len(result['cues']),'glosses':sum(len(c['words']) for c in result['cues']),'vocabulary':len(result['workbook']['words'])}))
