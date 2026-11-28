import json,os,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch,Mock
from PySide6.QtCore import QCoreApplication,QObject,Signal
import studio_paths,app as studio,chatgpt_rpc,pipeline
from chatgpt_rpc import account_summary,safe_message,CodexRpc

class FakeAccount(QObject):
    changed=Signal(str);connected=Signal()
    def __init__(self):super().__init__();self.state={'connected':False};self.logout=Mock();self.login=Mock()

class ConnectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.qt=QCoreApplication.instance() or QCoreApplication([])
    def test_api_account_is_never_accepted(self):
        self.assertFalse(account_summary({'account':{'type':'apiKey'}})['connected'])
        result=account_summary({'account':{'type':'chatgpt','email':'learner@example.test','planType':'plus','accessToken':'SECRET'}})
        self.assertTrue(result['connected']);self.assertNotIn('SECRET',json.dumps(result))
    def test_environment_does_not_borrow_credentials(self):
        with tempfile.TemporaryDirectory() as d,patch.object(studio_paths,'DATA',Path(d)),patch.object(studio_paths,'CHATGPT_HOME',Path(d)/'account'),patch.dict(os.environ,{'OPENAI_API_KEY':'SECRET','CODEX_HOME':'OTHER','AZURE_OPENAI_API_KEY':'SECRET','HTTPS_PROXY':'OTHER'}):
            env=studio_paths.codex_environment()
            self.assertNotIn('OPENAI_API_KEY',env);self.assertNotIn('AZURE_OPENAI_API_KEY',env)
            self.assertEqual(env['CODEX_HOME'],str(Path(d)/'account'));self.assertNotIn('HTTPS_PROXY',env)
            self.assertIn('cli_auth_credentials_store="keyring"',studio_paths.codex_config_args())
            self.assertIn('forced_login_method="chatgpt"',studio_paths.codex_config_args())
    def test_error_messages_do_not_expose_protocol_secrets(self):
        for error in ('bearer SECRET','https://auth.openai.com/?code=SECRET','429 SECRET','keyring SECRET'):
            self.assertNotIn('SECRET',safe_message(error))
    def test_missing_bundle_never_falls_back_to_installed_codex(self):
        with tempfile.TemporaryDirectory() as d,patch.object(studio_paths,'ROOT',Path(d)):
            with self.assertRaisesRegex(RuntimeError,'bundled'):studio_paths.codex_executable()
    def test_prepare_waits_and_resumes_once(self):
        account=FakeAccount();window=Mock();window.chatgpt=account
        with tempfile.TemporaryDirectory() as d,patch.object(studio,'STATE',Path(d)/'library.json'):
            b=studio.Bridge(window,read_only=True)
            with patch.object(b,'job') as job:
                b.prepareEpisode('banakum-s1e1');b.prepareEpisode('banakum-s1e1');job.assert_not_called()
                account.state['connected']=True;account.connected.emit();account.connected.emit()
                self.assertEqual(job.call_count,1)
    def test_english_does_not_require_chatgpt_and_cancel_clears_resume(self):
        account=FakeAccount();window=Mock();window.chatgpt=account
        with tempfile.TemporaryDirectory() as d,patch.object(studio,'STATE',Path(d)/'library.json'):
            b=studio.Bridge(window,read_only=True)
            with patch.object(b,'job') as job:
                b.prepareEpisode('english-friends-unit-4');self.assertEqual(job.call_count,1)
                b.prepareEpisode('banakum-s1e1');b.cancelPreparation('banakum-s1e1')
                account.state['connected']=True;account.connected.emit();self.assertEqual(job.call_count,1)
    def test_logout_blocked_during_generation(self):
        account=FakeAccount();window=Mock();window.chatgpt=account
        b=studio.Bridge(window,read_only=True);b.jobs=[object()];b.disconnectChatGPT();account.logout.assert_not_called()
        b.jobs=[];b.disconnectChatGPT();account.logout.assert_called_once()
    def test_generation_rejects_unsigned_account_before_process_start(self):
        with tempfile.TemporaryDirectory() as d,patch.object(pipeline,'CodexRpc') as rpc,patch.object(pipeline.subprocess,'Popen') as popen:
            rpc.return_value.call.return_value={'account':None}
            with self.assertRaisesRegex(RuntimeError,'Connect ChatGPT'):pipeline.codex_json('test',{},Path(d),print,threading.Event())
            popen.assert_not_called();rpc.return_value.close.assert_called_once()
    def test_rpc_dispatch_and_closed_pipe(self):
        import io,queue
        rpc=CodexRpc();reply=queue.Queue();rpc.pending[4]=reply
        proc=Mock();proc.stdout=io.StringIO('{"id":4,"result":{"ok":true}}\n{"method":"account/updated","params":{}}\n')
        rpc.proc=proc;rpc._read(proc)
        self.assertTrue(reply.get()['result']['ok']);self.assertEqual(rpc.events.get()['method'],'account/updated')
    def test_rpc_timeout_does_not_leave_pending_request(self):
        rpc=CodexRpc()
        with patch.object(rpc,'send'):
            with self.assertRaises(chatgpt_rpc.RpcError):rpc.call('test',timeout=.01,start=False)
        self.assertFalse(rpc.pending)

if __name__=='__main__':unittest.main()
