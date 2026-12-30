import platform,sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_all,copy_metadata
if sys.platform!='darwin':raise SystemExit('The native Mac app must be packaged on a macOS runner.')
root=Path(SPECPATH);arch=platform.machine();runtime=root/'runtime-macos'/arch
if arch not in ('arm64','x86_64'):raise SystemExit('Unsupported Mac architecture: '+arch)
datas=[(str(root/'ui'),'ui')];binaries=[];hiddenimports=[]
for name in ('seed.json','starter-lessons.json','tutu-lessons.json','english-unit.json','google-domains.json','auto_download.js'):
    datas.append((str(root/name),'.'))
for name in ('codex','node'):
    binaries.append((str(runtime/name/name),'runtime/'+name))
    for item in (runtime/name).iterdir():
        if item.is_file() and item.name!=name:datas.append((str(item),'runtime/'+name))
for package in ('faster_whisper','ctranslate2','av','tokenizers','yt_dlp_ejs','opencc'):
    d,b,h=collect_all(package);datas+=d;binaries+=b;hiddenimports+=h
for package in ('yt-dlp','faster-whisper','ctranslate2','huggingface-hub','opencc-python-reimplemented'):
    datas+=copy_metadata(package)
a=Analysis([str(root/'app.py')],pathex=[str(root)],binaries=binaries,datas=datas,hiddenimports=hiddenimports,
    excludes=['torch','tensorflow','transformers','scipy','pandas','matplotlib','IPython','notebook','PyQt5','PyQt6','PySide2','triton','pytest'])
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='VideoStudio',console=False,upx=False,
    target_arch=arch,entitlements_file=str(root/'macos-entitlements.plist'))
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='VideoStudio')
app=BUNDLE(coll,name='VideoStudio.app',icon=str(root/'ui/assets/logo-bold-v7.png'),
    bundle_identifier='local.videostudio.desktop',version='1.0.0',entitlements_file=str(root/'macos-entitlements.plist'),info_plist={
        'CFBundleDisplayName':'Video Studio','LSMinimumSystemVersion':'15.0',
        'NSHighResolutionCapable':True,'NSSupportsAutomaticGraphicsSwitching':True,
        'NSMicrophoneUsageDescription':'Record your pronunciation for speaking practice.',
        'NSLocalNetworkUsageDescription':'Connect the video interface to the local learning service on this Mac.'})
