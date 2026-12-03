"""MimiJi 0.12.0: reordering waiting queue items with the pointer and the keyboard."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, QSettings, Qt
from PySide6.QtQuick import QQuickItem
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from local_subtitle_tool.bridge import AppBridge
from local_subtitle_tool.core import JobConfig
from local_subtitle_tool.jobs import JobRegistry
from local_subtitle_tool.qml_gui import create_engine

CODES = ["FIRST", "SECOND", "THIRD"]


class QueueReorderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        QQuickStyle.setStyle("Basic")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name).resolve()
        settings = QSettings(str(root / "settings.ini"), QSettings.Format.IniFormat)
        self.bridge = AppBridge(
            settings=settings,
            registry=JobRegistry(root / "registry"),
            auto_diagnose=False,
        )
        for code in CODES:
            video = root / f"{code}.mp4"
            video.touch()
            self.bridge._queue.add(
                JobConfig(video_path=video, code=code, output_dir=root / "out" / code)
            )
        self.bridge.queueChanged.emit()
        self.engine = create_engine(self.bridge)
        self.window = self.engine.rootObjects()[0]
        self.bridge.showScreen("queue")
        self.window.show()
        self.settle()

    def tearDown(self) -> None:
        self.window.close()
        self.engine.deleteLater()
        self.settle()
        self._tmp.cleanup()

    def settle(self, rounds: int = 25) -> None:
        for _ in range(rounds):
            self.app.processEvents()
            QTest.qWait(5)

    def order(self) -> list[str]:
        return [item.job_config().code for item in self.bridge._queue.items]

    def handles(self) -> list[QQuickItem]:
        # Items hang under their visual parent, which findChildren does not follow.
        found: list[QQuickItem] = []
        pending = [self.window.contentItem()]
        while pending:
            item = pending.pop()
            if item.objectName() == "queueDragHandle" and item.isVisible():
                found.append(item)
            pending.extend(item.childItems())
        return sorted(found, key=lambda item: item.mapToScene(QPointF(0, 0)).y())

    def center(self, handle: QQuickItem) -> QPoint:
        point = handle.mapToScene(QPointF(handle.width() / 2, handle.height() / 2))
        return QPoint(int(point.x()), int(point.y()))

    def drag(self, handle: QQuickItem, rows: int) -> None:
        start = self.center(handle)
        step = 78  # the height of one waiting row
        buttons = Qt.MouseButton.LeftButton
        modifiers = Qt.KeyboardModifier.NoModifier
        QTest.mousePress(self.window, buttons, modifiers, start)
        self.settle(3)
        direction = -1 if rows < 0 else 1
        for pixels in range(0, rows * step + direction, 13 * direction):
            QTest.mouseMove(self.window, QPoint(start.x(), start.y() + pixels))
            self.settle(1)
        end = QPoint(start.x(), start.y() + rows * step)
        QTest.mouseRelease(self.window, buttons, modifiers, end)
        self.settle()

    def test_dragging_the_first_row_to_the_end_saves_the_new_order(self) -> None:
        self.assertEqual(len(self.handles()), 3)
        self.drag(self.handles()[0], 2)
        self.assertEqual(self.order(), ["SECOND", "THIRD", "FIRST"])

    def test_dragging_the_last_row_up_one_place(self) -> None:
        self.drag(self.handles()[2], -1)
        self.assertEqual(self.order(), ["FIRST", "THIRD", "SECOND"])

    def test_a_small_drag_leaves_the_order_alone(self) -> None:
        self.drag(self.handles()[1], 0)
        self.assertEqual(self.order(), CODES)

    def test_arrow_keys_move_the_row_and_keep_the_focus_on_it(self) -> None:
        self.handles()[0].forceActiveFocus()
        self.settle()
        QTest.keyClick(self.window, Qt.Key.Key_Down)
        self.settle()
        self.assertEqual(self.order(), ["SECOND", "FIRST", "THIRD"])
        # The rows were rebuilt; the moved row is second now and still has the focus.
        focused = [handle for handle in self.handles() if handle.hasActiveFocus()]
        self.assertEqual(len(focused), 1)
        self.assertIs(focused[0], self.handles()[1])
        QTest.keyClick(self.window, Qt.Key.Key_Down)
        self.settle()
        self.assertEqual(self.order(), ["SECOND", "THIRD", "FIRST"])
        # Past the end nothing changes.
        QTest.keyClick(self.window, Qt.Key.Key_Down)
        self.settle()
        self.assertEqual(self.order(), ["SECOND", "THIRD", "FIRST"])
        QTest.keyClick(self.window, Qt.Key.Key_Up)
        self.settle()
        self.assertEqual(self.order(), ["SECOND", "FIRST", "THIRD"])

    def test_a_running_item_is_not_moved(self) -> None:
        self.bridge._queue.mark_running(self.bridge._queue.items[0].item_id)
        self.bridge.queueChanged.emit()
        self.settle()
        self.assertEqual(len(self.handles()), 2)  # only the waiting rows have handles
        self.drag(self.handles()[0], 1)
        self.assertEqual(self.order(), ["FIRST", "THIRD", "SECOND"])


if __name__ == "__main__":
    unittest.main()
