import importlib.util
import tempfile
import unittest
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "notebook_checks", ROOT / "scripts/check_notebooks.py"
)
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)


class NotebookPolicyTests(unittest.TestCase):
    def test_legacy_rest_hosts_and_versions_are_rejected(self):
        for url in [
            "https://rest.runpod.io/v1/pods",
            "https://api.runpod.io/v1/pods",
            "https://api.runpod.ai/v1/endpoint/run",
        ]:
            with self.subTest(url=url), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "example.ipynb"
                notebook = nbformat.v4.new_notebook(
                    cells=[
                        nbformat.v4.new_code_cell("LIVE = False\nALLOW_MUTATIONS = False"),
                        nbformat.v4.new_markdown_cell(f"Request: {url}"),
                    ]
                )
                nbformat.write(notebook, path)
                with self.assertRaisesRegex(ValueError, "REST v2"):
                    checks.check(path, execute=False)


if __name__ == "__main__":
    unittest.main()
