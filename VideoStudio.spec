# Explicit assets: never include data/, sign-ins, personal media or learning answers.
from pathlib import Path
from PyInstaller.utils.hooks import collect_all,copy_metadata
root=Path(SPECPATH)
datas=[(str(root/'ui'),'ui'),(str(root/'runtime'),'runtime')]
for name in ('seed.json','starter-lessons.json','tutu-lessons.json','english-unit.json','google-domains.json','auto_download.js'):
    if (root/name).exists():datas.append((str(root/name),'.'))
binaries=[];hiddenimports=[]
for package in ('faster_whisper','ctranslate2','av','tokenizers','yt_dlp_ejs','opencc'):
    d,b,h=collect_all(package);datas+=d;binaries+=b;hiddenimports+=h
for package in ('yt-dlp','faster-whisper','ctranslate2','huggingface-hub','opencc-python-reimplemented'):
    datas+=copy_metadata(package)
a=Analysis([str(root/'app.py')],pathex=[str(root),str(root.parent/'.video-desktop-runtime')],
    binaries=binaries,datas=datas,hiddenimports=hiddenimports,
    excludes=['torch','tensorflow','transformers','scipy','pandas','matplotlib','IPython','notebook','PyQt5','PyQt6','PySide2','triton','pytest'],
    noarchive=False)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='VideoStudio',debug=False,
    bootloader_ignore_signals=False,strip=False,upx=False,console=False,
    icon=str(root/'ui/assets/logo-bold-v7.png'))
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='VideoStudio')
