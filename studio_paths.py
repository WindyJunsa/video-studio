"""Bundled assets are read-only; a packaged app keeps user data outside its files."""
import os,sys
from pathlib import Path
ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
def data_directory():
    if os.environ.get('VIDEO_STUDIO_DATA_DIR'):return Path(os.environ['VIDEO_STUDIO_DATA_DIR']).expanduser().resolve()
    if not getattr(sys,'frozen',False):return ROOT/'data'
    if sys.platform=='darwin':return Path.home()/'Library'/'Application Support'/'VideoStudio'
    if sys.platform=='win32':return Path(os.environ.get('LOCALAPPDATA',Path.home()/'AppData'/'Local'))/'VideoStudio'
    return Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'VideoStudio'

DATA=data_directory()
DATA.mkdir(parents=True,exist_ok=True)
CHATGPT_HOME=DATA/'chatgpt-account'

def runtime_binary(name):return ROOT/'runtime'/name/(name+'.exe' if sys.platform=='win32' else name)

def default_proxy():return 'http://127.0.0.1:7897' if sys.platform=='win32' else ''

def codex_executable():
    binary=runtime_binary('codex')
    if not binary.is_file():raise RuntimeError('The bundled ChatGPT component is missing. Reinstall Video Studio or run its runtime packaging step.')
    return str(binary)

def codex_environment():
    import json
    env=os.environ.copy()
    # Only this app's account may be used. Never inherit API billing credentials.
    for key in list(env):
        if key.startswith(('OPENAI_','AZURE_OPENAI_','CODEX_')):env.pop(key,None)
    CHATGPT_HOME.mkdir(parents=True,exist_ok=True)
    env['CODEX_HOME']=str(CHATGPT_HOME)
    settings=DATA/'settings.json'
    proxy=json.loads(settings.read_text(encoding='utf-8')).get('proxy','') if settings.exists() else ''
    for key in ('HTTP_PROXY','HTTPS_PROXY','http_proxy','https_proxy','ALL_PROXY','all_proxy'):env.pop(key,None)
    if proxy:env.update(HTTP_PROXY=proxy,HTTPS_PROXY=proxy,http_proxy=proxy,https_proxy=proxy)
    env['NO_PROXY']='localhost,127.0.0.1';env['no_proxy']=env['NO_PROXY']
    return env

def codex_config_args():
    return ['-c','cli_auth_credentials_store="keyring"','-c','forced_login_method="chatgpt"',
            '-c','model_provider="openai"','-c','web_search="disabled"']
