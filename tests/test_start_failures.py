"""Failed setup must stay stopped; recovery belongs to established streams."""
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import app


class StartFailureTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root = pathlib.Path(self.directory.name)
        for name, value in [('CONFIG', root/'settings.json'),
                            ('SESSION_FILE', root/'session.json'),
                            ('FFMPEG', 'unused-ffmpeg')]:
            patcher = patch.object(app, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.manager = app.Manager()
        self.manager.settings['device'] = '192.0.2.1:40000'
        self.manager.connect = Mock(return_value=self.manager.settings['device'])
        self.manager.adb = Mock(return_value='')

    def test_connection_failure_stays_stopped_and_preserves_diagnosis(self):
        self.manager.connect.side_effect = RuntimeError('Connection port changed')
        with self.assertRaisesRegex(RuntimeError, 'Connection port changed'):
            self.manager.start({})
        self.assertFalse(self.manager.wanted)
        self.assertEqual(self.manager.status()['error'], 'Connection port changed')
        self.manager.adb.assert_not_called()

    def test_invalid_settings_do_not_stop_an_existing_stream(self):
        self.manager.wanted = True
        with patch.object(self.manager, 'stop') as stop:
            with self.assertRaisesRegex(ValueError, 'Unsupported quality'):
                self.manager.start({'quality': 'invalid'})
        stop.assert_not_called()
        self.assertTrue(self.manager.wanted)

    def test_failed_tv_setup_is_cleaned_and_not_retried(self):
        self.manager.adb.side_effect = [RuntimeError('TV filesystem unavailable'), '', '']
        with self.assertRaisesRegex(RuntimeError, 'TV filesystem unavailable'):
            self.manager.start({})
        self.assertFalse(self.manager.wanted)
        self.assertIsNone(self.manager.remote)
        self.assertIsNone(self.manager.proc)
        self.assertEqual(self.manager.last_failure, 'TV filesystem unavailable')

    def test_explicit_start_gets_a_fresh_recovery_budget(self):
        self.manager.retries = 3
        self.manager.last_retry = 123
        self.manager.last_failure = 'old encoder error'
        with patch.object(self.manager, '_start'):
            self.manager.start({})
        self.assertEqual(self.manager.retries, 0)
        self.assertEqual(self.manager.last_retry, 0)
        self.assertEqual(self.manager.last_failure, '')

    def test_automatic_recovery_keeps_its_budget_and_intent(self):
        self.manager.wanted = True
        self.manager.retries = 2
        self.manager.connect.side_effect = RuntimeError('TV temporarily unavailable')
        with self.assertRaisesRegex(RuntimeError, 'TV temporarily unavailable'):
            self.manager.start({}, recovery=True)
        self.assertTrue(self.manager.wanted)
        self.assertEqual(self.manager.retries, 2)


if __name__ == '__main__':
    unittest.main()
