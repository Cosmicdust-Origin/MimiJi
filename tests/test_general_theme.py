"""Color themes: the palettes, the saved choice, and the general settings page."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, Qt, QtMsgType, QUrl, qInstallMessageHandler
from PySide6.QtGui import QColor
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import local_subtitle_tool
from local_subtitle_tool.bridge import (
    DEFAULT_DARK_THEME,
    DEFAULT_LIGHT_THEME,
    THEMES,
    AppBridge,
)
from local_subtitle_tool.i18n import translate
from local_subtitle_tool.jobs import JobRegistry
from local_subtitle_tool.qml_gui import create_engine

QML_DIR = Path(local_subtitle_tool.__file__).parent / "qml"


def luminance(color: QColor) -> float:
    def channel(value: float) -> float:
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    return (
        0.2126 * channel(color.redF())
        + 0.7152 * channel(color.greenF())
        + 0.0722 * channel(color.blueF())
    )


def contrast(a: str, b: str) -> float:
    high, low = sorted((luminance(QColor(a)), luminance(QColor(b))), reverse=True)
    return (high + 0.05) / (low + 0.05)


class ThemeCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        QQuickStyle.setStyle("Basic")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.settings_path = str(self.root / "settings.ini")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def make_bridge(self) -> AppBridge:
        return AppBridge(
            settings=QSettings(self.settings_path, QSettings.Format.IniFormat),
            registry=JobRegistry(self.root / "registry"),
            auto_diagnose=False,
        )

    def seed(self, **values: object) -> None:
        settings = QSettings(self.settings_path, QSettings.Format.IniFormat)
        for key, value in values.items():
            settings.setValue(key.replace("__", "/"), value)
        settings.sync()


class PaletteTests(ThemeCase):
    def palettes(self) -> dict:
        engine = QQmlEngine()
        component = QQmlComponent(engine)
        source = f'import QtQuick\nimport "{QUrl.fromLocalFile(str(QML_DIR)).toString()}"\n'
        body = "QtObject { property var themes: Theme.themes; property var order: Theme.order }"
        component.setData((source + body).encode(), QUrl())
        item = component.create()
        self.assertIsNotNone(item, component.errorString())
        data = item.property("themes").toVariant()
        order = list(item.property("order").toVariant())
        self.palettes_order = order
        return data

    def test_the_python_and_qml_theme_lists_agree(self) -> None:
        palettes = self.palettes()
        self.assertEqual(set(palettes), set(THEMES))
        self.assertEqual(sorted(self.palettes_order), sorted(THEMES))
        for name, palette in palettes.items():
            self.assertEqual(palette["dark"], THEMES[name], name)
        # The families the user asked for are all there.
        self.assertTrue({"ivory", "pink", "white"} <= set(THEMES))
        self.assertGreaterEqual(sum(1 for n in THEMES if "green" in n or n == "sage"), 2)

    def test_every_theme_keeps_readable_text(self) -> None:
        checks = [
            ("ink", ("paper", "paperDeep", "rail", "canvas"), 7.0),
            ("inkSoft", ("paper", "paperDeep", "rail"), 4.5),
            ("inkFaint", ("paper", "paperDeep", "rail"), 4.5),
            ("accent", ("paper", "paperDeep", "rail"), 4.5),
            ("danger", ("paper", "paperDeep"), 4.5),
            ("onPrimary", ("primary",), 4.5),
            ("onAccent", ("accent",), 4.5),
            ("onNotice", ("notice",), 7.0),
        ]
        for name, palette in self.palettes().items():
            for foreground, backgrounds, floor in checks:
                for background in backgrounds:
                    ratio = contrast(palette[foreground], palette[background])
                    self.assertGreaterEqual(
                        ratio, floor, f"{name}: {foreground} on {background} is {ratio:.2f}"
                    )

    def test_dark_themes_are_dark_and_light_themes_are_light(self) -> None:
        for name, palette in self.palettes().items():
            lit = luminance(QColor(palette["paper"]))
            self.assertEqual(lit < 0.1, THEMES[name], f"{name}: paper luminance {lit:.3f}")


class ThemeSettingTests(ThemeCase):
    def test_default_is_the_blue_hud_and_the_choice_is_saved(self) -> None:
        bridge = self.make_bridge()
        self.assertEqual(bridge.theme, DEFAULT_DARK_THEME)
        self.assertTrue(bridge.darkMode)
        bridge.theme = "pink"
        self.assertFalse(bridge.darkMode)
        again = self.make_bridge()
        self.assertEqual(again.theme, "pink")
        self.assertFalse(again.darkMode)

    def test_unknown_theme_is_ignored(self) -> None:
        bridge = self.make_bridge()
        bridge.theme = "neon"
        bridge.theme = ""
        self.assertEqual(bridge.theme, DEFAULT_DARK_THEME)
        self.seed(ui__theme="neon")
        self.assertEqual(self.make_bridge().theme, DEFAULT_DARK_THEME)

    def test_a_profile_from_before_color_themes_keeps_its_light_or_dark_choice(self) -> None:
        self.seed(ui__dark_mode=False)
        self.assertEqual(self.make_bridge().theme, DEFAULT_LIGHT_THEME)
        self.seed(ui__dark_mode=True)
        self.assertEqual(self.make_bridge().theme, DEFAULT_DARK_THEME)

    def test_the_quick_toggle_goes_back_to_the_last_theme_of_the_other_side(self) -> None:
        bridge = self.make_bridge()
        bridge.theme = "matrix-green"
        bridge.theme = "sage"
        bridge.darkMode = True
        self.assertEqual(bridge.theme, "matrix-green")
        bridge.darkMode = False
        self.assertEqual(bridge.theme, "sage")
        restored = self.make_bridge()
        restored.darkMode = True
        self.assertEqual(restored.theme, "matrix-green")

    def test_changing_the_theme_emits_a_signal_once(self) -> None:
        bridge = self.make_bridge()
        seen: list[str] = []
        bridge.themeChanged.connect(lambda: seen.append(bridge.theme))
        bridge.theme = "white"
        bridge.theme = "white"
        self.assertEqual(seen, ["white"])

    def test_japanese_names_exist(self) -> None:
        labels = ("블루 HUD", "매트릭스 그린", "아이보리", "연핑크", "화이트", "세이지 그린")
        for label in (*labels, "일반 설정"):
            self.assertNotEqual(translate(label, "ja"), label)


class GeneralPageTests(ThemeCase):
    def setUp(self) -> None:
        super().setUp()
        self.bridge = self.make_bridge()
        self.messages: list[str] = []

        def handler(mode, _context, message):  # type: ignore[no-untyped-def]
            if mode in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg):
                self.messages.append(message)

        self._previous = qInstallMessageHandler(handler)
        self.engine = create_engine(self.bridge)
        self.window = self.engine.rootObjects()[0]
        self.window.show()
        self.bridge.showScreen("general")
        self.settle()

    def tearDown(self) -> None:
        self.window.close()
        self.engine.deleteLater()
        self.settle()
        qInstallMessageHandler(self._previous)
        super().tearDown()

    def settle(self, rounds: int = 20) -> None:
        for _ in range(rounds):
            self.app.processEvents()
            QTest.qWait(5)

    def find_item(self, object_name: str):
        # Items hang under their visual parent, which findChild does not follow.
        pending = [self.window.contentItem()]
        while pending:
            item = pending.pop()
            if item.objectName() == object_name:
                return item
            pending.extend(item.childItems())
        return None

    def test_there_is_one_card_per_theme_and_clicking_one_applies_it(self) -> None:
        for name in THEMES:
            self.assertIsNotNone(self.find_item(f"themeCard_{name}"), name)
        card = self.find_item("themeCard_ivory")
        card.forceActiveFocus()
        QTest.keyClick(self.window, Qt.Key.Key_Return)
        self.settle()
        self.assertEqual(self.bridge.theme, "ivory")

    def test_the_page_can_be_opened_while_a_job_runs(self) -> None:
        self.bridge._busy = True
        self.bridge._screen = "running"
        self.bridge.showScreen("general")
        self.assertEqual(self.bridge.screen, "general")
        self.assertEqual(self.bridge.contextLabel, "일반 설정")

    def test_every_screen_builds_in_every_theme_without_qml_warnings(self) -> None:
        for name in THEMES:
            self.bridge.theme = name
            for screen in ("home", "running", "queue", "jobs", "diagnostic", "settings", "general"):
                self.bridge.showScreen(screen)
                self.settle(3)
        qml_messages = [m for m in self.messages if ".qml" in m or "QML" in m]
        self.assertEqual([], qml_messages)


if __name__ == "__main__":
    unittest.main()
