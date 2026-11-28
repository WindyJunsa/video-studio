"""Offline package smoke check. Does not access saved accounts or download models."""
import json,subprocess,tempfile
from pathlib import Path
from studio_paths import ROOT,runtime_binary

def run(output):
    result={}
    try:
        from PySide6 import QtCore,QtWebEngineCore
        from faster_whisper import WhisperModel
        import av,ctranslate2,yt_dlp,tokenizers
        result['imports']={'qt':QtCore.qVersion(),'av':av.__version__,'ctranslate2':ctranslate2.__version__}
        with tempfile.TemporaryDirectory(prefix='video-studio-check-') as directory:
            import studio_paths,chatgpt_rpc
            studio_paths.CHATGPT_HOME=Path(directory)/'account'
            rpc=chatgpt_rpc.CodexRpc()
            try:result['account']=chatgpt_rpc.account_summary(rpc.call('account/read',{'refreshToken':False}))
            finally:rpc.close()
        result['node']=subprocess.check_output([str(runtime_binary('node')),'--version'],text=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).strip()
        result['assets']=all((ROOT/file).is_file() for file in ['ui/index.html','ui/chatgpt.js','ui/dictionary.js','seed.json','english-unit.json','runtime/codex/LICENSE'])
        result['ok']=result['assets'] and not result['account']['connected']
    except Exception as error:result.update(ok=False,error=repr(error))
    Path(output).write_text(json.dumps(result,indent=2),encoding='utf-8')
    return 0 if result['ok'] else 1
