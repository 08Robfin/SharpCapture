import pathlib,sys,tempfile,threading,unittest
from unittest.mock import Mock,patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import app
class LifecycleTests(unittest.TestCase):
    def manager(self):
        m=app.Manager.__new__(app.Manager);m.lock=threading.RLock();m.cancel_start=threading.Event();m.wanted=True;m.audio=None;m.proc=Mock(pid=42);m.proc.poll.return_value=None;m.capture_remote='/data/local/tmp/sharpcapture-012345abcdef';m.settings={'device':'tv.local:5555'};m.log=None;m.remote=None;m.adb=Mock(return_value='');return m
    def test_stop_cleans_tv_before_terminating_worker(self):
        m=self.manager();events=[]
        class Response:
            def __enter__(self):events.append('remote-stop')
            def __exit__(self,*args):pass
        m.adb.side_effect=lambda *args,**kw:events.append('fallback')
        with tempfile.TemporaryDirectory() as d,patch.object(app,'SESSION_FILE',pathlib.Path(d)/'session.json'),patch.object(app.LOCAL_HTTP,'open',return_value=Response()),patch.object(app,'terminate_worker',side_effect=lambda p:events.append('terminate')):
            m.stop()
        self.assertEqual(events,['remote-stop','fallback','terminate']);self.assertFalse(m.wanted);self.assertIsNone(m.capture_remote);self.assertIsNone(m.proc)
    def test_failed_rpc_still_cleans_owned_session(self):
        m=self.manager()
        with tempfile.TemporaryDirectory() as d,patch.object(app,'SESSION_FILE',pathlib.Path(d)/'session.json'),patch.object(app.LOCAL_HTTP,'open',side_effect=OSError('closed')),patch.object(app,'terminate_worker'):
            m.stop()
        m.adb.assert_called_once();self.assertIsNone(m.capture_remote)
    def test_windows_terminates_child_tree(self):
        p=Mock(pid=42);p.poll.return_value=None
        with patch.object(app.subprocess,'run') as run:app.terminate_worker(p,windows=True)
        self.assertEqual(run.call_args.args[0],['taskkill','/PID','42','/T','/F'])
    def test_cleanup_rejects_foreign_or_injected_paths(self):
        for path in ['/vendor/bin/CaptureCmd.bin','/data/local/tmp/sharpcapture-x;id','/data/local/tmp/other','']:
            with self.assertRaises(ValueError):app.session_cleanup_command(path)

class LaunchTests(unittest.TestCase):
    def test_second_launch_opens_existing_interface(self):
        with patch.object(app.sys,'argv',['SharpCapture']),patch.object(app.http.server,'ThreadingHTTPServer',side_effect=OSError(app.errno.EADDRINUSE,'in use')),patch.object(app,'existing_host_running',return_value=True),patch.object(app.webbrowser,'open') as opened:
            app.main()
        opened.assert_called_once_with('http://127.0.0.1:8766/')
