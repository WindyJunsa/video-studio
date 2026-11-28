"""Local JSON-RPC transport to the bundled official Codex app server.

Never logs the protocol: auth URLs, tokens and account details stay private.
"""
import json,queue,subprocess,threading,time
from studio_paths import codex_executable,codex_environment,codex_config_args,DATA

class RpcError(RuntimeError):pass

class CodexRpc:
    def __init__(self):
        self.proc=None;self.pending={};self.lock=threading.Lock();self.write_lock=threading.Lock()
        self.start_lock=threading.Lock();self.counter=0;self.events=queue.Queue()
    def start(self):
        with self.start_lock:
            if self.proc and self.proc.poll() is None:return
            self.proc=subprocess.Popen([codex_executable(),*codex_config_args(),'app-server'],
                cwd=DATA,env=codex_environment(),stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,text=True,encoding='utf-8',bufsize=1,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            proc=self.proc
            threading.Thread(target=self._read,args=(proc,),daemon=True).start()
            try:
                self.call('initialize',{'clientInfo':{'name':'video_studio','title':'Video Studio','version':'1.0.0'}},start=False)
                self.send({'method':'initialized'})
            except Exception:
                self.close();raise
    def send(self,value):
        with self.write_lock:
            if not self.proc or self.proc.poll() is not None:raise RpcError('The ChatGPT connection stopped. Try connecting again.')
            self.proc.stdin.write(json.dumps(value,ensure_ascii=False)+'\n');self.proc.stdin.flush()
    def call(self,method,params=None,timeout=35,start=True):
        if start:self.start()
        with self.lock:
            self.counter+=1;ident=self.counter;reply=queue.Queue(maxsize=1);self.pending[ident]=reply
        try:
            self.send({'id':ident,'method':method,'params':params or {}})
            try:result=reply.get(timeout=timeout)
            except queue.Empty:raise RpcError('ChatGPT did not respond in time. Check your connection and retry.') from None
            if 'error' in result:raise RpcError(result['error'].get('message','ChatGPT connection failed.'))
            return result.get('result',{})
        finally:
            with self.lock:self.pending.pop(ident,None)
    def _read(self,proc):
        try:
            for line in proc.stdout:
                try:event=json.loads(line)
                except ValueError:continue
                if 'id' in event and 'method' not in event:
                    with self.lock:target=self.pending.get(event['id'])
                    if target:
                        try:target.put_nowait(event)
                        except queue.Full:pass
                elif 'method' in event:
                    if 'id' in event:
                        # Account integration never grants tool access or approval requests.
                        self.send({'id':event['id'],'error':{'code':-32601,'message':'Unsupported in Video Studio'}})
                    else:self.events.put(event)
        except (OSError,ValueError,RpcError):pass
        finally:
            with self.lock:targets=list(self.pending.values()) if self.proc is proc else []
            for target in targets:
                try:target.put_nowait({'error':{'message':'The ChatGPT connection closed. Please retry.'}})
                except queue.Full:pass
    def close(self):
        proc=self.proc
        if proc and proc.poll() is None:
            try:proc.terminate();proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)
        self.proc=None

def account_summary(result):
    account=result.get('account') or {}
    connected=account.get('type')=='chatgpt'
    return {'connected':connected,'email':account.get('email','') if connected else '',
            'plan':account.get('planType','') if connected else '',
            'state':'connected' if connected else 'disconnected'}

def safe_message(error):
    text=str(error).lower()
    if 'keyring' in text or 'credential' in text:return 'The system could not access the saved sign-in. Unlock your account and try again.'
    if any(x in text for x in ['usage limit','rate limit','quota','429']):return 'Your ChatGPT usage limit has been reached. Try later or check your plan in ChatGPT.'
    if 'bundled' in text or 'missing' in text:return 'The bundled ChatGPT component is missing. Reinstall Video Studio.'
    if 'time' in text or 'connection' in text:return 'ChatGPT could not be reached. Check the connection or proxy, then retry.'
    return 'ChatGPT could not complete this request. Reconnect your account and retry.'
