import pathlib
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import app
from desktop_lifecycle import CaptureChildren


class StartupCancellationTests(unittest.TestCase):
    def test_stop_during_connection_or_tv_setup_never_launches_worker(self):
        for stage in ('connection', 'mkdir'):
            with self.subTest(stage=stage), tempfile.TemporaryDirectory() as directory:
                root = pathlib.Path(directory)
                with patch.object(app, 'CONFIG', root/'settings.json'), \
                     patch.object(app, 'SESSION_FILE', root/'session.json'), \
                     patch.object(app, 'FFMPEG', 'unused'), \
                     patch.object(app.subprocess, 'Popen') as launch:
                    manager = app.Manager()
                    manager.settings['device'] = '192.0.2.1:40000'
                    entered = threading.Event()
                    release = threading.Event()
                    errors = []

                    def blocked(*args, **kwargs):
                        entered.set()
                        if not release.wait(3):raise RuntimeError('Test timed out')
                        return ''

                    manager.connect = Mock(side_effect=blocked if stage=='connection' else None)
                    manager.adb = Mock(return_value='')
                    if stage=='mkdir':
                        def adb(*args, **kwargs):
                            if 'mkdir -p' in str(args):return blocked()
                            return ''
                        manager.adb.side_effect = adb

                    def start():
                        try:manager.start({})
                        except RuntimeError as error:errors.append(str(error))

                    starter = threading.Thread(target=start)
                    stopper = threading.Thread(target=manager.stop)
                    starter.start()
                    try:
                        self.assertTrue(entered.wait(2))
                        stopper.start()
                        self.assertTrue(manager.cancel_start.wait(2))
                    finally:
                        release.set()
                        starter.join(3)
                        if stopper.ident is not None:stopper.join(3)
                    self.assertFalse(starter.is_alive())
                    self.assertFalse(stopper.is_alive())
                    self.assertEqual(errors, ['Capture start cancelled.'])
                    self.assertFalse(manager.wanted)
                    self.assertIsNone(manager.proc)
                    launch.assert_not_called()


class ChildCancellationTests(unittest.TestCase):
    def test_stop_during_child_creation_includes_that_child(self):
        children = CaptureChildren()
        entered = threading.Event()
        release = threading.Event()
        child = Mock()
        child.poll.return_value = None

        def launching(*args, **kwargs):
            entered.set()
            if not release.wait(3):raise RuntimeError('Test timed out')
            return child

        with patch('desktop_lifecycle.subprocess.Popen', side_effect=launching) as launch:
            starter = threading.Thread(target=lambda: children.start(['fake-media']))
            stopper = threading.Thread(target=children.terminate)
            starter.start()
            try:
                self.assertTrue(entered.wait(2))
                stopper.start()
            finally:
                release.set()
                starter.join(3)
                if stopper.ident is not None:stopper.join(3)
            self.assertFalse(starter.is_alive())
            self.assertFalse(stopper.is_alive())
            child.terminate.assert_called_once()
            self.assertIsNone(children.start(['late-adb']))
            launch.assert_called_once()

    def test_stop_is_idempotent_and_prevents_first_child(self):
        children = CaptureChildren()
        self.assertTrue(children.terminate())
        self.assertFalse(children.terminate())
        with patch('desktop_lifecycle.subprocess.Popen') as launch:
            self.assertIsNone(children.start(['fake-media']))
        launch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
