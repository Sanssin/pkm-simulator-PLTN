from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from touch_panel.base_app import TouchPanelBaseWindow, get_layout_spec, _PYQT_AVAILABLE


class TouchPanelBaseAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if _PYQT_AVAILABLE:
            from PyQt5.QtWidgets import QApplication
            cls.app = QApplication.instance() or QApplication([])
        else:
            cls.app = None

    def test_layout_spec_has_core_sections(self) -> None:
        spec = get_layout_spec()

        self.assertIn("PLTN", spec.title)
        self.assertGreaterEqual(len(spec.control_groups), 3)
        self.assertGreaterEqual(len(spec.status_cards), 6)

    def test_layout_spec_contains_expected_controls(self) -> None:
        spec = get_layout_spec()
        labels = {button.label for group in spec.control_groups for button in group}

        self.assertIn("DARURAT", labels)
        self.assertIn("ATUR ULANG", labels)
        self.assertIn("BATANG PENGAMAN ▲", labels)

    def test_layout_spec_contains_expected_status_cards(self) -> None:
        spec = get_layout_spec()
        titles = {card.title for card in spec.status_cards}

        self.assertIn("Pressurizer", titles)
        self.assertIn("Daya Termal", titles)
        self.assertIn("Status Sistem", titles)

    def _create_mock_screen(self, name: str, width: int, height: int, x: int = 0, y: int = 0):
        screen = MagicMock()
        screen.name.return_value = name
        geom = MagicMock()
        geom.width.return_value = width
        geom.height.return_value = height
        geom.x.return_value = x
        geom.y.return_value = y
        geom.topLeft.return_value = MagicMock()
        geom.size.return_value = MagicMock()
        screen.geometry.return_value = geom
        return screen

    @patch("touch_panel.base_app._PYQT_AVAILABLE", True)
    @patch("PyQt5.QtWidgets.QApplication.screens")
    def test_detect_target_screen_10_01_inch_resolution(self, mock_screens) -> None:
        if not _PYQT_AVAILABLE:
            self.skipTest("PyQt5 not available")
        # Mock dual screen setup: TV (1920x1080) and 10.01" Touchscreen (1280x800)
        screen_tv = self._create_mock_screen("XWAYLAND0", 1920, 1080, 0, 0)
        screen_touch = self._create_mock_screen("XWAYLAND1", 1280, 800, 1920, 0)
        mock_screens.return_value = [screen_tv, screen_touch]

        win = TouchPanelBaseWindow(windowed=True)
        detected = win._detect_target_screen()

        self.assertEqual(detected, screen_touch)

    @patch("touch_panel.base_app._PYQT_AVAILABLE", True)
    @patch("PyQt5.QtWidgets.QApplication.screens")
    def test_detect_target_screen_by_hdmi_name(self, mock_screens) -> None:
        if not _PYQT_AVAILABLE:
            self.skipTest("PyQt5 not available")
        screen_hdmi1 = self._create_mock_screen("HDMI-A-1", 1920, 1080, 0, 0)
        screen_hdmi2 = self._create_mock_screen("HDMI-A-2", 1920, 1080, 1920, 0)
        mock_screens.return_value = [screen_hdmi1, screen_hdmi2]

        win = TouchPanelBaseWindow(windowed=True)
        detected = win._detect_target_screen()

        self.assertEqual(detected, screen_hdmi2)

    @patch("touch_panel.base_app._PYQT_AVAILABLE", True)
    @patch("PyQt5.QtWidgets.QApplication.screens")
    def test_detect_target_screen_relative_size(self, mock_screens) -> None:
        if not _PYQT_AVAILABLE:
            self.skipTest("PyQt5 not available")
        # 4K monitor (3840x2160) and 10.01" panel (1024x600 fallback or 1280x720)
        screen_4k = self._create_mock_screen(":0.0", 3840, 2160, 0, 0)
        screen_touch = self._create_mock_screen(":0.1", 1280, 720, 3840, 0)
        mock_screens.return_value = [screen_4k, screen_touch]

        win = TouchPanelBaseWindow(windowed=True)
        detected = win._detect_target_screen()

        self.assertEqual(detected, screen_touch)

    @patch("touch_panel.base_app._PYQT_AVAILABLE", True)
    @patch("PyQt5.QtWidgets.QApplication.screens")
    def test_detect_target_screen_single_screen(self, mock_screens) -> None:
        if not _PYQT_AVAILABLE:
            self.skipTest("PyQt5 not available")
        screen_single = self._create_mock_screen("HDMI-A-1", 1280, 800, 0, 0)
        mock_screens.return_value = [screen_single]

        win = TouchPanelBaseWindow(windowed=True)
        detected = win._detect_target_screen()

        self.assertEqual(detected, screen_single)

    def test_local_scram_sequential_pump_shutdown(self) -> None:
        if not _PYQT_AVAILABLE:
            self.skipTest("PyQt5 not available")
        win = TouchPanelBaseWindow(windowed=True)
        win.sim_safety_rod = 100
        win.sim_shim_rod = 80
        win.sim_regulating_rod = 60
        win.sim_pump_primary = 1.0
        win.target_pump_primary = 1.0
        win.sim_pump_secondary = 1.0
        win.target_pump_secondary = 1.0
        win.sim_pump_tertiary = 1.0
        win.target_pump_tertiary = 1.0

        win._update_local_simulation("EMERGENCY")
        self.assertTrue(win.sim_emergency)

        # t < 12.5s: rods drop, pumps stay ON for decay heat cooling
        for _ in range(50):  # 5.0s
            win._run_local_simulation_step()
        self.assertEqual(win.sim_safety_rod, 0)
        self.assertEqual(win.target_pump_primary, 1.0)
        self.assertEqual(win.target_pump_secondary, 1.0)
        self.assertEqual(win.target_pump_tertiary, 1.0)

        # t = 13.0s: Primary shuts down first
        for _ in range(80):
            win._run_local_simulation_step()
        self.assertEqual(win.target_pump_primary, 0.0)
        self.assertEqual(win.target_pump_secondary, 1.0)
        self.assertEqual(win.target_pump_tertiary, 1.0)

        # t = 21.0s: Secondary shuts down next
        for _ in range(80):
            win._run_local_simulation_step()
        self.assertEqual(win.target_pump_secondary, 0.0)
        self.assertEqual(win.target_pump_tertiary, 1.0)

        # t = 35.5s: Tertiary finishes shutting down
        for _ in range(145):
            win._run_local_simulation_step()
        self.assertEqual(win.target_pump_tertiary, 0.0)
        self.assertEqual(win.sim_pump_primary, 0.0)
        self.assertEqual(win.sim_pump_secondary, 0.0)
        self.assertEqual(win.sim_pump_tertiary, 0.0)
        win.close()

    def test_auto_only_mode_disables_manual_and_lofa_buttons(self) -> None:
        if not _PYQT_AVAILABLE:
            self.skipTest("PyQt5 not available")
        from PyQt5.QtWidgets import QPushButton

        win = TouchPanelBaseWindow(windowed=True)
        try:
            self.assertTrue(win.auto_only_mode)
            start_btn = win.findChild(QPushButton, "hudStartBtn")
            auto_btn = win.findChild(QPushButton, "hudAutoBtn")
            lofa_btn = win.findChild(QPushButton, "hudLofaBtn")
            credits_btn = win.findChild(QPushButton, "hudCreditsBtn")

            self.assertFalse(start_btn.isEnabled())
            self.assertFalse(lofa_btn.isEnabled())
            self.assertTrue(auto_btn.isEnabled())
            self.assertTrue(credits_btn.isEnabled())
            self.assertIn("(Dinonaktifkan)", start_btn.text())
            self.assertIn("(Dinonaktifkan)", lofa_btn.text())

            # Guard blocks programmatic manual/lofa confirmation overlay & keeps dashboard index 1
            win._show_confirmation_overlay("manual")
            self.assertIsNone(getattr(win, "_pending_mode", None))
            self.assertFalse(win._confirmation_overlay.isVisible())

            win._show_confirmation_overlay("lofa")
            self.assertIsNone(getattr(win, "_pending_mode", None))
            self.assertFalse(win._confirmation_overlay.isVisible())

            win._update_ui_displays()
            self.assertEqual(win.body_stack.currentIndex(), 1)

            # Auto mode confirmation and reset flow still work normally
            auto_btn.click()
            self.assertEqual(win._pending_mode, "auto")
            self.assertTrue(win._confirmation_overlay.isVisible())

            win._confirm_mode()
            self.assertTrue(win.sim_auto_running)
            self.assertEqual(win.sim_mode, "Otomatis")
            self.assertEqual(win.body_stack.currentIndex(), 1)

            win._execute_action("REACTOR_RESET")
            self.assertEqual(win.stacked_widget.currentIndex(), 0)
        finally:
            win.close()

    def test_auto_only_mode_false_restores_all_three_modes(self) -> None:
        if not _PYQT_AVAILABLE:
            self.skipTest("PyQt5 not available")
        from PyQt5.QtWidgets import QPushButton

        win = TouchPanelBaseWindow(windowed=True, auto_only_mode=False)
        try:
            start_btn = win.findChild(QPushButton, "hudStartBtn")
            auto_btn = win.findChild(QPushButton, "hudAutoBtn")
            lofa_btn = win.findChild(QPushButton, "hudLofaBtn")

            self.assertTrue(start_btn.isEnabled())
            self.assertTrue(auto_btn.isEnabled())
            self.assertTrue(lofa_btn.isEnabled())
            self.assertEqual(start_btn.text(), "Mulai Mode\nManual")
            self.assertEqual(lofa_btn.text(), "Simulasi\nLOFA")

            start_btn.click()
            self.assertEqual(win._pending_mode, "manual")
            self.assertTrue(win._confirmation_overlay.isVisible())
        finally:
            win.close()


if __name__ == "__main__":
    unittest.main()
