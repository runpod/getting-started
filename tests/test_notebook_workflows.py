"""Regression checks for the actual cells people copy or run out of order."""

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock, patch

from runpod.cli.groups.config import functions as credential_store

from runpod_starter import ApiError, segment

ROOT = Path(__file__).resolve().parents[1]


def cells(path):
    return json.loads((ROOT / "notebooks" / path).read_text(encoding="utf-8"))["cells"]


def tagged_source(path, tag):
    return "".join(
        next(cell for cell in cells(path) if tag in cell["metadata"].get("tags", []))["source"]
    )


class NotebookWorkflowTests(unittest.TestCase):
    def test_cancel_after_completion_explains_the_race(self):
        client = Mock()
        client.request.side_effect = [ApiError(409), {"status": "COMPLETED"}]
        output = io.StringIO()
        source = tagged_source("serverless/05_jobs.ipynb", "cancel-job")
        source = source.replace('JOB_TO_CANCEL = ""', 'JOB_TO_CANCEL = "test-job"')
        with contextlib.redirect_stdout(output):
            exec(
                source,
                {
                    "LIVE": True,
                    "ALLOW_MUTATIONS": True,
                    "client": client,
                    "endpoint_id": "test-endpoint",
                    "ApiError": ApiError,
                    "segment": segment,
                },
            )
        self.assertIn("already COMPLETED", output.getvalue())
        self.assertEqual(client.request.call_args.args, ("GET", "/test-endpoint/status/test-job"))

    def test_nonterminal_cancel_conflict_is_not_reported_as_success(self):
        client = Mock()
        client.request.side_effect = [ApiError(409), {"status": "IN_PROGRESS"}]
        source = tagged_source("serverless/05_jobs.ipynb", "cancel-job")
        source = source.replace('JOB_TO_CANCEL = ""', 'JOB_TO_CANCEL = "test-job"')
        with self.assertRaises(ApiError):
            exec(
                source,
                {
                    "LIVE": True,
                    "ALLOW_MUTATIONS": True,
                    "client": client,
                    "endpoint_id": "test-endpoint",
                    "ApiError": ApiError,
                    "segment": segment,
                },
            )

    def test_setup_fast_path_needs_no_key_entry_or_installer(self):
        code = [
            "".join(cell["source"])
            for cell in cells("00_start_here.ipynb")
            if cell["cell_type"] == "code"
        ]
        namespace = {}
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(credential_store, "CREDENTIAL_FILE", str(Path(directory) / "config.toml")),
            patch.dict(os.environ, {"RUNPOD_API_KEY": "", "RUNPOD_PROFILE": ""}),
            patch("dotenv.load_dotenv"),
            patch("pathlib.Path.cwd", return_value=ROOT),
            patch("subprocess.run") as install,
            patch("getpass.getpass") as prompt,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            for index in (0, 1, 3, 4):
                exec(compile(code[index], f"setup:{index}", "exec"), namespace)
            install.assert_not_called()
            prompt.assert_not_called()
            self.assertFalse(namespace["connection_verified"])

    def test_playground_accepts_new_text_without_original_sample_assertions(self):
        spec = importlib.util.spec_from_file_location(
            "sample_application", ROOT / "examples/queue-worker/application.py"
        )
        application = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(application)
        displayed = []
        namespace = {"analyze": application.analyze, "pprint": displayed.append}
        source = tagged_source("01_choose_your_path.ipynb", "playground")
        exec(source.replace('"Hello Runpod"', '"Ship ship with Runpod"'), namespace)
        self.assertEqual(displayed[0]["words"], 4)
        self.assertEqual(displayed[0]["top_words"][0], {"word": "ship", "count": 2})

    def test_missing_endpoint_is_explained_before_transport(self):
        source = tagged_source("serverless/05_jobs.ipynb", "endpoint-settings")
        client = Mock()
        with patch.dict(os.environ, {"RUNPOD_ENDPOINT_ID": ""}):
            with self.assertRaisesRegex(ValueError, "Paste your endpoint ID"):
                exec(source, {"os": os, "LIVE": True, "client": client})
        client.request.assert_not_called()

    def test_catalog_displays_selected_fields_and_empty_accounts(self):
        responses = {
            "/catalog/gpus": {
                "gpus": [
                    {
                        "id": "gpu-test",
                        "memory": 24,
                        "pool": "ADA_24",
                        "cudaVersions": [{"version": "12.8", "availability": "HIGH"}],
                    }
                ]
            },
            "/catalog/cpus": {"cpus": []},
            "/catalog/datacenters": {"dataCenters": []},
            "/pods": {"pods": []},
            "/serverless": {"endpoints": []},
        }
        client = Mock()
        client.request.side_effect = lambda method, path, **kwargs: responses[path]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            namespace = {"LIVE": True, "client": client, "catalog_params": {}, "pprint": print}
            exec(tagged_source("rest-api/02_inventory.ipynb", "catalog-summary"), namespace)
        self.assertEqual(namespace["gpu_rows"][0]["pod_gpu_id"], "gpu-test")
        self.assertIn("new account", output.getvalue())

    def test_external_http_cell_uses_saved_key_over_real_loopback_http(self):
        class Service(BaseHTTPRequestHandler):
            def do_POST(self):
                self.server.seen_auth = self.headers.get("Authorization")
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                assert self.path == "/analyze" and body == {"text": "Build build ship"}
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"words":3,"unique_words":2}')

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Service)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with (
                tempfile.TemporaryDirectory() as directory,
                patch.object(
                    credential_store, "CREDENTIAL_FILE", str(Path(directory) / "config.toml")
                ),
                patch.dict(os.environ, {"RUNPOD_API_KEY": "", "RUNPOD_PROFILE": ""}),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                credential_store.set_credentials("synthetic-saved-key")
                source = tagged_source("flash/08_http_api.ipynb", "external-http")
                source = source.replace(
                    'ENDPOINT_URL = ""', f'ENDPOINT_URL = "http://127.0.0.1:{server.server_port}"'
                )
                source = source.replace("CALL_HTTP = False", "CALL_HTTP = True")
                exec(compile(source, "external-http-cell", "exec"), {})
                self.assertEqual(server.seen_auth, "Bearer synthetic-saved-key")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


class MountPlanTests(unittest.TestCase):
    """Notebook 09 must mount a volume in that volume's own datacenter."""

    def run_plan(self, *, created="", env=None, override=""):
        source = tagged_source("storage/09_volumes_and_s3.ipynb", "mount-plan")
        source = source.replace('VOLUME_DATACENTER = ""', f"VOLUME_DATACENTER = {override!r}")
        namespace = {
            "created_volume_id": created or None,
            "volume_payload": {"name": "starter-data", "size": 10, "dataCenter": "EU-RO-1"},
            "os": os,
            "pprint": lambda value: None,
        }
        with patch.dict(os.environ, env or {}, clear=False):
            for name in ("RUNPOD_NETWORK_VOLUME_ID", "RUNPOD_NETWORK_VOLUME_DATACENTER"):
                if name not in (env or {}):
                    os.environ.pop(name, None)
            exec(source, namespace)
        return namespace["mount_fragment"]

    def test_existing_volume_uses_supplied_datacenter_not_sample(self):
        fragment = self.run_plan(env={"RUNPOD_NETWORK_VOLUME_ID": "vol123"}, override="US-CA-2")
        self.assertEqual(fragment["dataCenterIds"], ["US-CA-2"])
        self.assertEqual(fragment["mounts"]["network"][0]["volumeId"], "vol123")

    def test_existing_volume_datacenter_can_come_from_environment(self):
        fragment = self.run_plan(
            env={
                "RUNPOD_NETWORK_VOLUME_ID": "vol123",
                "RUNPOD_NETWORK_VOLUME_DATACENTER": "EUR-IS-1",
            }
        )
        self.assertEqual(fragment["dataCenterIds"], ["EUR-IS-1"])

    def test_existing_volume_without_datacenter_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "datacenter"):
            self.run_plan(env={"RUNPOD_NETWORK_VOLUME_ID": "vol123"})

    def test_volume_created_by_notebook_uses_its_payload_datacenter(self):
        fragment = self.run_plan(created="new-vol")
        self.assertEqual(fragment["dataCenterIds"], ["EU-RO-1"])
        self.assertEqual(fragment["mounts"]["network"][0]["volumeId"], "new-vol")

    def test_created_volume_ignores_a_stale_existing_volume_setting(self):
        fragment = self.run_plan(
            created="new-vol", env={"RUNPOD_NETWORK_VOLUME_DATACENTER": "US-CA-2"}
        )
        self.assertEqual(fragment["dataCenterIds"], ["EU-RO-1"])


if __name__ == "__main__":
    unittest.main()
