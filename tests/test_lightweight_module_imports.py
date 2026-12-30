import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class LightweightModuleImportTests(unittest.TestCase):
    def test_espn_modules_import_without_selenium(self):
        code = """
import importlib.abc
import sys

class BlockSelenium(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if fullname == "selenium" or fullname.startswith("selenium."):
            raise ModuleNotFoundError("No module named 'selenium'")
        return None

sys.meta_path.insert(0, BlockSelenium())
import scripts.collect_player_snapshots
"""
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
