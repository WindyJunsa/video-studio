"""Validate a native Windows package against the prepared starter lessons."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

root=Path(__file__).resolve().parent
app=root/'dist/VideoStudio'
resources=app/'_internal'
output=root/'windows-ui-check'
output.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(prefix='video-studio-test-') as directory:
    env=os.environ.copy();env['VIDEO_STUDIO_DATA_DIR']=directory
    for language,count in [('hy',666),('en',359),('zh',6)]:
        command=[str(app/'VideoStudio.exe'),'--screenshot','--quick-check']
        if language=='en':command.append('--english')
        if language=='zh':command.append('--chinese')
        with (output/f'{language}-launch.log').open('w') as log:
            subprocess.run(command,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=90)
        report=json.loads((resources/'ui-diagnostic.json').read_text(encoding='utf-8'))
        assert report['ready']=='complete' and report['language']==language and report['cueCount']==count, report
        assert report['starterCounts']=={'banakum-s1e1':666,'banakum-s1e2':0,'banakum-s1e3':0,'banakum-s1e4':0,'english-friends-unit-4':359,'mandarin-intro':0,'tutu-01':6,'tutu-02':6,'tutu-03':6}, report
        assert ('Play scene' if language=='zh' else 'Next step') in report['text'], report
        assert not report['metrics']['dictionaryLoaded'], report
        for source,dest in [('ui-diagnostic.json',f'{language}-interface.json'),('preview.png',f'{language}-window.png')]:
            shutil.copy2(resources/source,output/dest);(resources/source).unlink()
    (output/'result.json').write_text(json.dumps({'ok':True,'architecture':'x86_64','preparedStarters':True,'languages':['hy','en','zh']}),encoding='utf-8')
print('All three native Windows interfaces and prepared starters passed.')
