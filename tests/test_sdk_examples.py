"""Exercise SDK 2.2.1 registration and its local streaming runner without cloud calls."""

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples/queue-worker"))
from streaming_handler import handler as stream_handler  # noqa: E402


def load_example(folder):
    name = folder.replace("-", "_")
    spec = importlib.util.spec_from_file_location(name, ROOT / "examples" / folder / "main.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class SDKExampleTests(unittest.IsolatedAsyncioTestCase):
    async def test_http_service_contract_locally(self):
        module = load_example("flash-api")
        # __wrapped__ is the original service class; route calls here are local, never .post().
        service = module.TextAPI.__wrapped__()
        self.assertEqual(await service.health(), {"status": "ok"})
        self.assertEqual(
            await service.analyze({"text": "Build build ship"}), {"words": 3, "unique_words": 2}
        )
        with self.assertRaises(ValueError):
            await service.analyze({"text": ""})

    async def test_gpu_app_registration_without_remote_invocation(self):
        module = load_example("flash-gpu")
        self.assertEqual(module.app.name, "starter-gpu")
        self.assertTrue(callable(module.sum_squares.remote))

    async def test_sdk_streaming_runner_returns_json_chunks(self):
        # The pinned SDK's CLI local mode uses the non-generator runner. Use its streaming runner.
        from runpod.serverless.modules.rp_job import run_job_generator

        job = {"id": "local-sdk-stream", "input": {"text": "ship ship build", "top_k": 2}}
        outputs = [chunk async for chunk in run_job_generator(stream_handler, job)]
        self.assertEqual(
            outputs,
            [
                {"output": {"index": 0, "word": "ship", "count": 2}},
                {"output": {"index": 1, "word": "build", "count": 1}},
            ],
        )


if __name__ == "__main__":
    unittest.main()
