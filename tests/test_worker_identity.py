import io
import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import app


class WorkerIdentityTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root = pathlib.Path(self.directory.name)
        for name, value in [('CONFIG', root/'settings.json'),
                            ('SESSION_FILE', root/'session.json'),
                            ('DATA', root), ('FFMPEG', 'unused')]:
            patcher = patch.object(app, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.manager = app.Manager()
        self.manager.settings['device'] = '192.0.2.1:40000'
        self.manager.connect = Mock()
        self.manager.adb = Mock(return_value='')

    def response(self, value):
        return io.BytesIO(json.dumps(value).encode())

    def test_foreign_worker_cannot_make_start_succeed(self):
        foreign = {'session': '/data/local/tmp/sharpcapture-ffffffffffff',
                   'frames': 9000, 'fps': 30, 'stopped': False}
        child = Mock()
        child.poll.return_value = None
        with patch.object(app.subprocess, 'Popen', return_value=child), \
             patch.object(app, 'terminate_worker') as terminate, \
             patch.object(app.LOCAL_HTTP, 'open', side_effect=lambda *a, **k: self.response(foreign)):
            with self.assertRaisesRegex(RuntimeError, 'different capture session'):
                self.manager.start({})
        self.assertFalse(self.manager.wanted)
        self.assertIsNone(self.manager.proc)
        terminate.assert_called_once_with(child)

    def test_foreign_or_malformed_status_cannot_report_healthy_frames(self):
        self.manager.proc = Mock()
        self.manager.proc.poll.return_value = None
        self.manager.capture_remote = '/data/local/tmp/sharpcapture-012345abcdef'
        for value in [[], {'session': 'foreign', 'frames': 9000, 'stopped': False}]:
            with self.subTest(value=value), patch.object(app.LOCAL_HTTP, 'open', side_effect=lambda *a, **k: self.response(value)):
                status = self.manager.status()
            self.assertEqual(status['frames'], 0)
            self.assertEqual(status['fps'], 0)
            self.assertTrue(status['stopped'])
            self.assertIn('different capture session', status['error'])

    def test_current_worker_status_is_accepted(self):
        self.manager.capture_remote = '/data/local/tmp/sharpcapture-012345abcdef'
        state = {'session': self.manager.capture_remote, 'frames': 42}
        with patch.object(app.LOCAL_HTTP, 'open', return_value=self.response(state)):
            self.assertEqual(self.manager.worker_status(), state)


if __name__ == '__main__':
    unittest.main()
