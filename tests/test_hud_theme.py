"""The blue HUD theme: every screen builds in both themes, and the new widgets follow their data."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, QtMsgType, qInstallMessageHandler
from PySide6.QtGui import QColor
from PySide6.QtQuick import QQuickItem
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from local_subtitle_tool.bridge import AppBridge
from local_subtitle_tool.jobs import JobRegistry
from local_subtitle_tool.qml_gui import create_engine

SCREENS = ["home", "running", "queue", "jobs", "diagnostic", "settings", "done"]


def contrast(foreground: str, background: str) -> float:
    def luminance(color: QColor) -> float:
        def channel(value: float) -> float:
            return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

        return (
            0.2126 * channel(color.redF())
            + 0.7152 * channel(color.greenF())
            + 0.0722 * channel(color.blueF())
        )

    a, b = luminance(QColor(foreground)), luminance(QColor(background))
    high, low = max(a, b), min(a, b)
    return (high + 0.05) / (low + 0.05)


class HudThemeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        QQuickStyle.setStyle("Basic")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name).resolve()
        self.bridge = AppBridge(
            settings=QSettings(str(root / "settings.ini"), QSettings.Format.IniFormat),
            registry=JobRegistry(root / "registry"),
            auto_diagnose=False,
        )
        self.messages: list[str] = []

        def handler(mode, _context, message):  # type: ignore[no-untyped-def]
            if mode in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
                self.messages.append(message)

        self._previous = qInstallMessageHandler(handler)
        self.engine = create_engine(self.bridge)
        self.window = self.engine.rootObjects()[0]
        self.window.show()

    def tearDown(self) -> None:
        self.window.close()
        self.engine.deleteLater()
        self.settle()
        qInstallMessageHandler(self._previous)
        self._tmp.cleanup()

    def settle(self, rounds: int = 20) -> None:
        for _ in range(rounds):
            self.app.processEvents()
            QTest.qWait(5)

    def walk(self):
        pending = [self.window.contentItem()]
        while pending:
            item: QQuickItem = pending.pop()
            yield item
            pending.extend(item.childItems())

    def test_every_screen_builds_in_both_themes_without_qml_warnings(self) -> None:
        for dark in (True, False):
            self.bridge.darkMode = dark
            for screen in SCREENS:
                self.bridge.showScreen(screen)
                self.settle(4)
        # The offscreen platform ships no fonts; only complaints about QML itself count.
        qml_messages = [m for m in self.messages if ".qml" in m or "QML" in m]
        self.assertEqual([], qml_messages)

    def test_the_accent_keeps_its_contrast_on_both_canvases(self) -> None:
        # Dark: accent on the canvas and on a panel; light: the deeper accent on paper.
        self.assertGreaterEqual(contrast("#27c8ff", "#03070d"), 7.0)
        self.assertGreaterEqual(contrast("#27c8ff", "#08121e"), 7.0)
        self.assertGreaterEqual(contrast("#0a6a9c", "#fbfbf9"), 4.5)
        # Faint text on the dark canvas and panels stays readable.
        self.assertGreaterEqual(contrast("#6a8fa8", "#03070d"), 4.5)
        self.assertGreaterEqual(contrast("#6a8fa8", "#08121e"), 4.5)
        self.assertGreaterEqual(contrast("#86aec6", "#08121e"), 7.0)
        self.assertGreaterEqual(contrast("#d6eefc", "#08121e"), 12.0)

    def test_the_running_screen_shows_the_progress_widgets(self) -> None:
        self.bridge._busy = True
        self.bridge._phase_index = 1
        self.bridge._overall_progress = 0.5
        self.bridge._phase_progress = 0.25
        self.bridge.showScreen("running")
        self.bridge.stateChanged.emit()
        self.settle()

        def visible_of(kind: str) -> list[QQuickItem]:
            return [
                item
                for item in self.walk()
                if item.isVisible() and item.metaObject().className().startswith(kind)
            ]

        for expected in ("TickRing", "HatchBar", "Waveform", "BracketFrame"):
            self.assertTrue(visible_of(expected), expected)
        rings = visible_of("TickRing")
        self.assertEqual(1, len(rings))
        self.assertAlmostEqual(0.5, rings[0].property("value"))
        bars = visible_of("HatchBar")
        # Done phase full, current phase at its own progress, the rest empty.
        values = sorted(round(bar.property("value"), 2) for bar in bars)
        self.assertEqual([0.0, 0.0, 0.25, 1.0], values)


if __name__ == "__main__":
    unittest.main()
