"""Non-blocking account actions; OAuth is owned by the official local runtime."""
import json,queue
from urllib.parse import urlparse
from PySide6.QtCore import QObject,QThread,QTimer,Signal,QUrl
from PySide6.QtGui import QDesktopServices
from chatgpt_rpc import CodexRpc,account_summary,safe_message

class AccountTask(QThread):
    succeeded=Signal(object);failed=Signal(str)
    def __init__(self,fn):super().__init__();self.fn=fn
    def run(self):
        try:self.succeeded.emit(self.fn())
        except Exception as e:self.failed.emit(safe_message(e))

class ChatGPTConnection(QObject):
    changed=Signal(str);connected=Signal();
    def __init__(self,parent=None,diagnostic=False):
        super().__init__(parent);self.rpc=CodexRpc();self.diagnostic=diagnostic;self.tasks=[];self.login_id=None;self.login_url=None
        self.state={'connected':False,'state':'disconnected','message':'Connect your own ChatGPT account. No API key is needed.'}
        self.timer=QTimer(self);self.timer.timeout.connect(self.drain);self.timer.start(300)
        if not diagnostic:QTimer.singleShot(1000,self.refresh)
    def emit_state(self,**changes):self.state.update(changes);self.changed.emit(json.dumps(self.state,ensure_ascii=False))
    def run(self,fn,callback):
        if self.tasks:return False
        task=AccountTask(fn);self.tasks.append(task)
        task.succeeded.connect(callback);task.failed.connect(lambda message:self.emit_state(state='error',message=message))
        task.finished.connect(lambda:(self.tasks.remove(task),task.deleteLater()));task.start();return True
    def refresh(self):
        if self.diagnostic:return
        def done(result):
            was_connected=self.state.get('connected',False)
            summary=account_summary(result)
            if self.login_id and not summary['connected']:return
            self.emit_state(**summary,message='Connected. Generation uses your ChatGPT account and its usage limits.' if summary['connected'] else 'Connect your own ChatGPT account. No API key is needed.')
            if summary['connected'] and not was_connected:self.connected.emit()
        self.run(lambda:self.rpc.call('account/read',{'refreshToken':False}),done)
    def login(self):
        if self.diagnostic:return
        if self.login_id:
            if self.login_url:QDesktopServices.openUrl(QUrl(self.login_url))
            return
        def done(result):
            url=result.get('authUrl','');parts=urlparse(url)
            if parts.scheme!='https' or parts.hostname not in ('auth.openai.com','auth0.openai.com','chatgpt.com'):
                self.emit_state(state='error',message='An unexpected sign-in address was returned. Please retry.');return
            self.login_id=result.get('loginId');self.login_url=url
            self.emit_state(state='waiting',message='Finish signing in on the official OpenAI page. This app will connect automatically.')
            if not QDesktopServices.openUrl(QUrl(url)):self.emit_state(state='waiting',message='The browser could not open. Click Connect again to reopen sign-in.')
        if self.run(lambda:self.rpc.call('account/login/start',{'type':'chatgpt'}),done):
            self.emit_state(state='connecting',message='Opening secure ChatGPT sign-in…')
    def cancel_login(self):
        if not self.login_id:return
        ident=self.login_id
        def done(_):
            self.login_id=None;self.login_url=None;self.emit_state(state='disconnected',connected=False,message='Sign-in cancelled.');QTimer.singleShot(100,self.refresh)
        self.run(lambda:self.rpc.call('account/login/cancel',{'loginId':ident}),done)
    def logout(self):
        if self.diagnostic:return
        def done(_):
            self.login_id=None;self.login_url=None;self.emit_state(state='disconnected',connected=False,email='',plan='',message='Signed out of Video Studio. Your saved learning work is still here.')
        self.run(lambda:self.rpc.call('account/logout'),done)
    def drain(self):
        while True:
            try:event=self.rpc.events.get_nowait()
            except queue.Empty:break
            method=event.get('method');params=event.get('params',{})
            if method=='account/login/completed' and self.login_id and params.get('loginId')==self.login_id:
                self.login_id=None;self.login_url=None
                if params.get('success'):
                    self.emit_state(state='connected',connected=True,message='ChatGPT connected.');QTimer.singleShot(100,self.refresh);self.connected.emit()
                else:self.emit_state(state='disconnected',connected=False,message='Sign-in did not finish. You can try again.')
            elif method=='account/updated' and not self.login_id:QTimer.singleShot(100,self.refresh)
    def close(self):
        self.timer.stop();self.rpc.close()
        for task in list(self.tasks):task.wait(5000)
