from __future__ import annotations

import ast
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def _spec_source() -> str:
    return (ROOT / "packaging" / "mimiji.spec").read_text(encoding="utf-8")


class _Distribution:
    """The parts of importlib.metadata.Distribution the license collector reads."""

    version = "1.0"
    metadata = {"Name": "demo", "License-Expression": "MIT"}

    def __init__(self, base: Path, files: list[str]) -> None:
        self.base = base
        self.files = files

    def read_text(self, name: str) -> str | None:
        return "demo" if name == "top_level.txt" else None

    def locate_file(self, file: str) -> Path:
        return self.base / file


class PackagingSpecTests(unittest.TestCase):
    def test_external_icu_runtime_is_removed_from_bundled_binaries(self) -> None:
        source = _spec_source()

        self.assertIn("EXTERNAL_ICU_DLL", source)
        self.assertIn("without_external_icu(without_unused_qt(_analysis.binaries))", source)

    def test_personal_startup_files_are_not_bundled(self) -> None:
        tree = ast.parse(_spec_source())
        excludes = next(
            ast.literal_eval(node.value)
            for node in tree.body
            if isinstance(node, ast.Assign)
            and [getattr(target, "id", "") for target in node.targets] == ["excludes"]
        )

        self.assertLessEqual({"sitecustomize", "usercustomize"}, set(excludes))
        # Both executables are analysed with that list.
        self.assertIn("excludes=excludes,", _spec_source())


class LicenseCollectionTests(unittest.TestCase):
    def test_python_caches_are_not_copied_with_the_license_files(self) -> None:
        script = ROOT / "packaging" / "collect_licenses.py"
        spec = importlib.util.spec_from_file_location("collect_licenses", script)
        assert spec is not None and spec.loader is not None
        collector = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(collector)
        files = [
            "demo-1.0.dist-info/licenses/LICENSE",
            "demo-1.0.dist-info/licenses/AUTHORS.py",
            "demo-1.0.dist-info/licenses/__pycache__/AUTHORS.cpython-314.pyc",
            "demo-1.0.dist-info/licenses/NOTICE.pyc",
        ]
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory) / "site-packages"
            for name in files:
                (base / name).parent.mkdir(parents=True, exist_ok=True)
                (base / name).write_text("text", encoding="utf-8")
            build = Path(directory) / "build"
            (build / "_internal" / "demo").mkdir(parents=True)
            with patch.object(
                collector.metadata,
                "distributions",
                return_value=[_Distribution(base, files)],
            ):
                self.assertEqual(collector.main(build), 0)
            copied = sorted(path.name for path in (build / "licenses" / "demo").iterdir())
            index = (build / "licenses" / "INDEX.txt").read_text(encoding="utf-8")

        self.assertEqual(copied, ["AUTHORS.py", "LICENSE"])
        self.assertIn("2 file(s)", index)


if __name__ == "__main__":
    unittest.main()
