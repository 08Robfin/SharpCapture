import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from media_pipeline import adb_stream_args


class MediaTransportTests(unittest.TestCase):
    def test_windows_media_avoids_shell_stdout_translation(self):
        self.assertEqual(adb_stream_args(windows=True), ['exec-out'])

    def test_other_platforms_keep_shell_v2(self):
        self.assertEqual(adb_stream_args(windows=False), ['shell', '-T'])

    def test_explicit_diagnostic_transport_is_preserved(self):
        self.assertEqual(adb_stream_args('exec-out', windows=False), ['exec-out'])
        self.assertEqual(adb_stream_args('shell-v2', windows=True), ['shell', '-T'])
        with self.assertRaises(ValueError):
            adb_stream_args('invalid')


if __name__ == '__main__':
    unittest.main()
