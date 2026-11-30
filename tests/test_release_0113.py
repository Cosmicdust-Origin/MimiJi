"""MimiJi 0.11.3: one window per data folder, and a clear message for a job in use."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from local_subtitle_tool import providers, qml_gui
from local_subtitle_tool.i18n import translate as translate_ui
from local_subtitle_tool.single_instance import AlreadyRunning, acquire_instance_lock

SOURCE_ROOT = Path(__file__).resolve().parents[1] / "src"
# Another process that takes the lock, reports it and then waits to be told to leave.
HOLDER = """
import sys
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from local_subtitle_tool.single_instance import acquire_instance_lock
lock = acquire_instance_lock(Path(sys.argv[2]))
print("locked", flush=True)
sys.stdin.readline()
lock.unlock()
"""


class InstanceLockTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.data = Path(self._tmp.name) / "data"
        self.holders: list[subprocess.Popen[str]] = []

    def tearDown(self) -> None:
        for process in self.holders:
            if process.poll() is None:
                process.kill()
            process.communicate()
        self._tmp.cleanup()

    def hold(self) -> subprocess.Popen[str]:
        process = subprocess.Popen(
            [sys.executable, "-c", HOLDER, str(SOURCE_ROOT), str(self.data)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        self.holders.append(process)
        assert process.stdout is not None
        self.assertEqual(process.stdout.readline().strip(), "locked")
        return process

    def test_second_process_is_refused_until_the_first_leaves(self) -> None:
        holder = self.hold()
        with self.assertRaises(AlreadyRunning):
            acquire_instance_lock(self.data)
        holder.communicate("\n", timeout=30)
        lock = acquire_instance_lock(self.data)
        self.assertTrue(lock.isLocked())
        lock.unlock()

    def test_lock_left_by_a_killed_process_is_taken_over(self) -> None:
        holder = self.hold()
        holder.kill()
        holder.communicate(timeout=30)
        lock = acquire_instance_lock(self.data)
        self.assertTrue(lock.isLocked())
        lock.unlock()

    def test_second_window_leaves_before_the_queue_is_loaded(self) -> None:
        with (
            patch.object(qml_gui, "setup_logging", return_value=None),
            patch.object(qml_gui, "_install_exception_hooks"),
            patch.object(qml_gui, "acquire_instance_lock", side_effect=AlreadyRunning("x")),
            patch.object(qml_gui, "_show_already_running") as shown,
            patch.object(qml_gui, "AppBridge") as bridge,
        ):
            self.assertEqual(qml_gui.run_gui(), 0)
        shown.assert_called_once_with()
        bridge.assert_not_called()

    def test_messages_have_japanese(self) -> None:
        for text in (
            qml_gui.ALREADY_RUNNING_TITLE,
            qml_gui.ALREADY_RUNNING_MESSAGE,
            str(providers.JobInUseError(Path("batch_0000_provider_output.json"))),
        ):
            with self.subTest(text=text):
                self.assertNotRegex(translate_ui(text, "ja"), "[가-힣]")


class JobInUseTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows file sharing rules")
    def test_a_file_held_open_is_reported_as_a_job_in_use(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "batch_0000_provider_output.json"
            with output.open("w", encoding="utf-8"):
                with self.assertRaises(providers.JobInUseError) as caught:
                    providers._clear_previous_output(output)
            message = str(caught.exception)
            self.assertIn("다른 MimiJi", message)
            self.assertIn(output.name, message)
            # Nothing but the file name: the message is shown on screen.
            self.assertNotIn(directory, message)
            providers._clear_previous_output(output)
            self.assertFalse(output.exists())

    def test_other_permission_errors_are_unchanged(self) -> None:
        error = PermissionError(13, "denied")
        with patch.object(Path, "unlink", side_effect=error):
            with self.assertRaises(PermissionError) as caught:
                providers._clear_previous_output(Path("x.json"))
        self.assertIs(caught.exception, error)


if __name__ == "__main__":
    unittest.main()
