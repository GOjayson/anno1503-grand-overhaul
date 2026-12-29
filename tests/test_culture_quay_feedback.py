"""Exercise the status panel without creating a real window or starting a game."""

import ctypes
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import quay_feedback as feedback


class QuayFeedbackTests(unittest.TestCase):
    def test_latest_site_wins_and_click_remains_readable(self):
        overlay = feedback.QuayFeedback(42)
        with patch.object(feedback, "monotonic", return_value=0) as clock:
            overlay.show(False, "Fish")
            overlay.show(True, "Ready")
            self.assertEqual(overlay._active(), (True, "Ready"))
            clock.return_value = .66
            self.assertIsNone(overlay._active())
            overlay.show(False, "Ships", seconds=3)
            clock.return_value = 3.5
            overlay.show(True, "Ready")
            self.assertEqual(overlay._active(), (False, "Ships"))
            clock.return_value = 3.7
            self.assertEqual(overlay._active(), (True, "Ready"))
            clock.return_value = 4.2
            self.assertIsNone(overlay._active())

    def test_no_repaint_on_refresh_and_clear_on_focus_loss(self):
        overlay = feedback.QuayFeedback(42)
        overlay.show(False, "Fish")
        bounds = (5, 0, 0, 1280, 720)
        with patch.object(feedback, "_Panel") as cls, patch.object(feedback, "monotonic", return_value=0):
            panel = cls.return_value
            panel.client.side_effect = [bounds, bounds, None]
            with patch.object(overlay._wake, "wait"), patch.object(
                    overlay._stop, "is_set", side_effect=[False, False, False, True]):
                overlay._run()
            panel.draw.assert_called_once_with(bounds, False, "Fish")
            panel.hide.assert_called_once()
            self.assertIsNone(overlay._active())
            panel.close.assert_called_once()

    def test_click_through_foreground_client_and_no_activation(self):
        user, gdi = Mock(), Mock()
        with patch.object(ctypes, "WinDLL", create=True, side_effect=[user, gdi]):
            panel = feedback._Panel(42)
        styles = user.CreateWindowExW.call_args.args[0]
        self.assertEqual(styles & 0x080800A0, 0x080800A0)
        user.GetForegroundWindow.return_value = 7
        user.IsIconic.return_value = False

        def client_rect(hwnd, rect):
            rect._obj.right, rect._obj.bottom = 1280, 720
            return True

        user.GetClientRect.side_effect = client_rect
        user.GetWindowThreadProcessId.side_effect = lambda _, p: setattr(p._obj, "value", 41) or 1
        self.assertIsNone(panel.client())
        user.GetWindowThreadProcessId.side_effect = lambda _, p: setattr(p._obj, "value", 42) or 1
        bounds = panel.client()
        self.assertEqual(bounds, (7, 0, 0, 1280, 720))
        panel.draw(bounds, True, "Kade gereed")
        user.ShowWindow.assert_called_once_with(panel.hwnd, 4)
        user.GetForegroundWindow.return_value = 8
        panel.draw(bounds, False, "Visgrond")
        user.ShowWindow.assert_called_with(panel.hwnd, 0)
        self.assertEqual(gdi.DeleteObject.call_count, 4)
        self.assertEqual(gdi.DeleteDC.call_count, 2)
        self.assertEqual(user.ReleaseDC.call_count, 2)
        panel.close()
        user.DestroyWindow.assert_called_once_with(panel.hwnd)
