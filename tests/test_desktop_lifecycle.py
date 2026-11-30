import pathlib
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from desktop_lifecycle import ViewerLeases
import app


class ViewerTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.viewers = ViewerLeases(lambda: self.now)

    def test_last_tab_closes_after_grace(self):
        self.viewers.heartbeat('one')
        self.viewers.leave('one')
        self.now = 7
        self.assertFalse(self.viewers.expired())
        self.now = 9
        self.assertTrue(self.viewers.expired())

    def test_reload_and_other_tabs_keep_host_alive(self):
        self.viewers.heartbeat('one')
        self.viewers.leave('one')
        self.now = 3
        self.viewers.heartbeat('two')
        self.now = 10
        self.assertFalse(self.viewers.expired())
        self.viewers.leave('two')
        self.now = 19
        self.assertTrue(self.viewers.expired())

    def test_lost_browser_expires_but_short_interruption_does_not(self):
        self.viewers.heartbeat('one')
        self.now = 60
        self.assertFalse(self.viewers.expired())
        self.viewers.heartbeat('one')
        self.now = 100
        self.assertFalse(self.viewers.expired())
        self.now = 151
        self.assertTrue(self.viewers.expired())

    def test_recovery_cannot_start_during_shutdown(self):
        with patch.object(app, 'SHUTTING_DOWN') as closing:
            closing.is_set.return_value = True
            with self.assertRaisesRegex(RuntimeError, 'closing'):
                app.Manager().start({})


if __name__ == '__main__':unittest.main()
