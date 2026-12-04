"""Run the real SDK worker server in a subprocess and send actual HTTP requests."""

import contextlib
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]


@contextlib.contextmanager
def worker_server(entrypoint):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    environment = {key: value for key, value in os.environ.items() if not key.startswith("RUNPOD_")}
    environment.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8", OTEL_SDK_DISABLED="true")
    with tempfile.TemporaryFile() as log:
        process = subprocess.Popen(
            [
                sys.executable,
                entrypoint,
                "--rp_serve_api",
                "--rp_api_host",
                "127.0.0.1",
                "--rp_api_port",
                str(port),
            ],
            cwd=ROOT / "examples/queue-worker",
            env=environment,
            stdout=log,
            stderr=log,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        url = f"http://127.0.0.1:{port}"
        try:
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError("SDK worker exited before HTTP readiness")
                try:
                    if requests.get(url + "/openapi.json", timeout=1).status_code == 200:
                        break
                except requests.ConnectionError:
                    time.sleep(0.1)
            else:
                raise TimeoutError("SDK worker did not become ready within 25 seconds")
            yield url
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


class WorkerHTTPTests(unittest.TestCase):
    def test_queue_success_invalid_input_recovery_and_concurrent_isolation(self):
        with worker_server("handler.py") as url:
            invalid = requests.post(
                url + "/runsync", json={"input": {"text": ""}}, timeout=5
            ).json()
            self.assertEqual(invalid["status"], "FAILED")

            def submit(index):
                response = requests.post(
                    url + "/runsync", json={"input": {"text": f"row {index} row"}}, timeout=10
                )
                response.raise_for_status()
                result = response.json()
                self.assertEqual(result["status"], "COMPLETED")
                self.assertEqual(result["output"]["words"], 3)
                self.assertEqual(result["output"]["top_words"][0], {"word": "row", "count": 2})
                return result["id"]

            with ThreadPoolExecutor(max_workers=4) as pool:
                ids = list(pool.map(submit, range(8)))
            self.assertEqual(len(set(ids)), 8)

    def test_streaming_through_actual_sdk_http_server(self):
        with worker_server("streaming_handler.py") as url:
            submitted = requests.post(
                url + "/run", json={"input": {"text": "ship ship build", "top_k": 2}}, timeout=5
            ).json()
            # SDK local API uses POST here; the Runpod cloud job API uses GET.
            result = requests.post(url + "/stream/" + submitted["id"], timeout=5).json()
            self.assertEqual(result["status"], "COMPLETED")
            self.assertEqual(
                result["stream"],
                [
                    {"output": {"index": 0, "word": "ship", "count": 2}},
                    {"output": {"index": 1, "word": "build", "count": 1}},
                ],
            )


if __name__ == "__main__":
    unittest.main()
