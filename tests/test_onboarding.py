"""The setup notebook must be usable before the project dependencies are installed."""

import contextlib
import importlib.metadata
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from runpod.cli.groups.config import functions as credential_store

ROOT = Path(__file__).resolve().parents[1]


class OnboardingTests(unittest.TestCase):
    def setUp(self):
        notebook = json.loads((ROOT / "notebooks/00_start_here.ipynb").read_text(encoding="utf-8"))
        self.cells = [
            "".join(cell["source"]) for cell in notebook["cells"] if cell["cell_type"] == "code"
        ]

    def test_missing_dependencies_can_be_detected_without_installing_anything(self):
        namespace = {}
        with (
            contextlib.redirect_stdout(io.StringIO()),
            patch("pathlib.Path.cwd", return_value=ROOT),
        ):
            exec(compile(self.cells[0], "setup:environment", "exec"), namespace)
            with (
                patch(
                    "importlib.metadata.version",
                    side_effect=importlib.metadata.PackageNotFoundError,
                ),
                patch("subprocess.run") as install,
            ):
                exec(compile(self.cells[1], "setup:dependencies", "exec"), namespace)
            install.assert_not_called()
            self.assertIn("runpod", namespace["missing_packages"])
            self.assertFalse(namespace["LIVE"])
            # A later step gives an actionable setup message before importing third-party packages.
            with self.assertRaisesRegex(RuntimeError, "Complete step 2"):
                exec(compile(self.cells[3], "setup:login-check", "exec"), namespace)

    def test_local_install_targets_this_kernel_and_repository(self):
        namespace = {}
        with (
            contextlib.redirect_stdout(io.StringIO()),
            patch("pathlib.Path.cwd", return_value=ROOT),
        ):
            exec(compile(self.cells[0], "setup:environment", "exec"), namespace)
            with patch("importlib.metadata.version", return_value="2.2.1"):
                exec(compile(self.cells[1], "setup:dependencies", "exec"), namespace)
        command = namespace["install_command"]
        self.assertEqual(command[0], namespace["sys"].executable)
        self.assertEqual(command[1:5], ["-m", "pip", "install", "-e"])
        self.assertEqual(command[5], f"{ROOT}[notebooks,dev]")

    def test_masked_key_is_saved_for_other_notebooks_without_printing_it(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "config.toml"
            output = io.StringIO()
            namespace = {"missing_packages": [], "ROOT": ROOT, "os": os}
            source = self.cells[2].replace("SAVE_API_KEY = False", "SAVE_API_KEY = True")
            with (
                patch.object(credential_store, "CREDENTIAL_FILE", str(config)),
                patch.dict(os.environ, {"RUNPOD_PROFILE": ""}),
                patch("dotenv.load_dotenv"),
                patch("getpass.getpass", return_value="test-key-from-masked-prompt") as prompt,
                contextlib.redirect_stdout(output),
            ):
                exec(compile(source, "setup:save-key", "exec"), namespace)
                self.assertEqual(
                    credential_store.get_credentials()["api_key"], "test-key-from-masked-prompt"
                )
            prompt.assert_called_once()
            self.assertNotIn("entered_key", namespace)
            self.assertNotIn("test-key-from-masked-prompt", output.getvalue())

    def test_entered_key_is_removed_when_saving_fails(self):
        namespace = {"missing_packages": [], "ROOT": ROOT, "os": os}
        source = self.cells[2].replace("SAVE_API_KEY = False", "SAVE_API_KEY = True")
        with (
            patch("dotenv.load_dotenv"),
            patch("getpass.getpass", return_value="test-key-not-to-retain"),
            patch.object(credential_store, "set_credentials", side_effect=OSError("write failed")),
            self.assertRaises(OSError),
        ):
            exec(compile(source, "setup:save-key", "exec"), namespace)
        self.assertNotIn("entered_key", namespace)


if __name__ == "__main__":
    unittest.main()
