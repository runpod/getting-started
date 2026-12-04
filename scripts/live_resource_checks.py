"""Disposable-resource acceptance checks used only by the opt-in live runner."""

import ast
import asyncio
import base64
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from runpod_starter import ApiError, wait_for_job


def wait_for_exec(client, pod_id, command, timeout=240):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            result = client.request(
                "POST", f"/pods/{pod_id}/exec", payload={"command": command, "timeoutSeconds": 20}
            )
            if result.get("exitCode") == 0 and not result.get("timedOut"):
                return result
            raise RuntimeError("Pod command failed: " + result.get("stderr", "")[:500])
        except ApiError as error:
            if error.status_code not in {404, 409, 503}:
                raise
        time.sleep(3)
    raise TimeoutError("Pod did not become ready for command execution")


def assert_absent(client, path):
    try:
        client.request("GET", path)
    except ApiError as error:
        if error.status_code == 404:
            return
        raise
    raise AssertionError("Resource still exists after cleanup: " + path)


def check_infrastructure(client, root, run_id, record, args):
    volume_id = pod_id = gpu_pod_id = None
    try:
        catalog = client.request(
            "GET",
            "/catalog/cpus/cpu3c",
            params={"include": "AVAILABILITY", "product": "POD", "vcpuCount": 2},
        )
        if not any(
            dc["id"] == "EU-RO-1" and dc.get("availability") != "NONE"
            for dc in catalog.get("dataCenters", [])
        ):
            raise RuntimeError("No CPU Pod capacity in the selected S3-compatible test datacenter")
        volume = client.request(
            "POST",
            "/network-volumes",
            payload={"name": f"starter-test-{run_id}", "size": 10, "dataCenter": "EU-RO-1"},
        )
        volume_id = volume["id"]
        record("create network volume", status="passed", resource_id=volume_id)
        pod = client.request(
            "POST",
            "/pods",
            payload={
                "name": f"starter-cpu-test-{run_id}",
                "cloud": "SECURE",
                "image": "python:3.12-slim-bookworm",
                "cpu": {"id": "cpu3c", "vcpuCount": 2},
                "disk": 5,
                "cmd": ["sleep", "900"],
                "dataCenterIds": ["EU-RO-1"],
                "mounts": {"network": [{"volumeId": volume_id, "path": "/workspace"}]},
            },
        )
        pod_id = pod["id"]
        record("create CPU Pod", status="passed", resource_id=pod_id)
        encoded = {
            name: base64.b64encode((root / "examples/queue-worker" / name).read_bytes()).decode()
            for name in ("application.py", "handler.py", "streaming_handler.py")
        }
        program = (
            "import base64,json,pathlib,sys; p=pathlib.Path('/tmp/starter'); p.mkdir(exist_ok=True); "
            f"files={encoded!r}; "
            "[(p/name).write_bytes(base64.b64decode(data)) for name,data in files.items()]; "
            "sys.path.insert(0,str(p)); from handler import handler; "
            "r=handler({'input':{'text':'Build build ship'}}); assert r['words']==3; "
            "pathlib.Path('/workspace/starter-check.json').write_text(json.dumps(r)); print('workload-passed')"
        )
        result = wait_for_exec(client, pod_id, ["python", "-c", program])
        assert "workload-passed" in result["stdout"]
        record("real worker workload on CPU Pod", status="passed")
        client.request("POST", f"/pods/{pod_id}/action", payload={"action": "stop"})
        deadline = time.monotonic() + 90
        while client.request("GET", f"/pods/{pod_id}")["status"] != "EXITED":
            if time.monotonic() > deadline:
                raise TimeoutError("Pod did not stop")
            time.sleep(2)
        client.request("POST", f"/pods/{pod_id}/action", payload={"action": "start"})
        verify = "import json,pathlib; r=json.loads(pathlib.Path('/workspace/starter-check.json').read_text()); assert r['words']==3; print('persistent-output-passed')"
        result = wait_for_exec(client, pod_id, ["python", "-c", verify])
        assert "persistent-output-passed" in result["stdout"]
        record("Pod stop/start and volume persistence", status="passed")

        if args.s3_access_key_file and args.s3_secret_key_file:
            import boto3
            from botocore.config import Config

            s3 = boto3.client(
                "s3",
                endpoint_url="https://s3api-eu-ro-1.runpod.io",
                region_name="EU-RO-1",
                aws_access_key_id=args.s3_access_key_file.read_text().strip(),
                aws_secret_access_key=args.s3_secret_key_file.read_text().strip(),
                config=Config(
                    signature_version="s3v4",
                    connect_timeout=10,
                    read_timeout=30,
                    retries={"max_attempts": 2},
                    s3={"addressing_style": "path"},
                ),
            )
            key = f"starter-checks/{run_id}.json"
            try:
                s3.put_object(Bucket=volume_id, Key=key, Body=b'{"result":"passed"}')
                with s3.get_object(Bucket=volume_id, Key=key)["Body"] as stream:
                    assert json.loads(stream.read()) == {"result": "passed"}
                record("network volume S3 round-trip", status="passed")
            finally:
                s3.delete_object(Bucket=volume_id, Key=key)
        else:
            record(
                "network volume S3 round-trip",
                status="not_run",
                reason="Separate S3 credentials needed",
            )

        # Use the actual notebook GPU payload, changing only the disposable resource name.
        notebook = json.loads(
            (root / "notebooks/rest-api/03_pod_lifecycle.ipynb").read_text(encoding="utf-8")
        )
        for cell in notebook["cells"]:
            if cell["cell_type"] == "code":
                for node in ast.parse("".join(cell["source"])).body:
                    if isinstance(node, ast.Assign) and any(
                        isinstance(t, ast.Name) and t.id == "pod_payload" for t in node.targets
                    ):
                        payload = ast.literal_eval(node.value)
        payload["name"] = f"starter-gpu-pod-test-{run_id}"
        gpu_pod = client.request("POST", "/pods", payload=payload)
        gpu_pod_id = gpu_pod["id"]
        record("notebook GPU Pod create", status="passed", resource_id=gpu_pod_id)
        result = wait_for_exec(
            client,
            gpu_pod_id,
            [
                "python",
                "-c",
                "import torch; assert torch.cuda.is_available(); assert torch.arange(10,device='cuda').sum().item()==45; print(torch.cuda.get_device_name(0))",
            ],
            timeout=300,
        )
        record("notebook Pod CUDA execution", status="passed", device=result["stdout"].strip())
    finally:
        cleanup_errors = []
        for resource_id in (gpu_pod_id, pod_id):
            if resource_id:
                try:
                    client.request("DELETE", f"/pods/{resource_id}")
                    assert_absent(client, f"/pods/{resource_id}")
                    record("Pod cleanup", status="passed", resource_id=resource_id)
                except Exception as error:
                    cleanup_errors.append(str(error))
                    record("Pod cleanup", status="failed", resource_id=resource_id)
        if volume_id:
            try:
                client.request("DELETE", f"/network-volumes/{volume_id}")
                assert_absent(client, f"/network-volumes/{volume_id}")
                record("network volume cleanup", status="passed", resource_id=volume_id)
            except Exception as error:
                cleanup_errors.append(str(error))
                record("network volume cleanup", status="failed", resource_id=volume_id)
        if cleanup_errors:
            raise RuntimeError("Resource cleanup needs attention: " + "; ".join(cleanup_errors))


def check_deployed_queue(client, root, run_id, record, report_dir):
    from runpod.apps.api import AppsApiClient
    from runpod.apps.manage import delete_app

    app_name = f"starter-queue-test-{run_id}"
    sdk = AppsApiClient(api_key=client.api_key)
    with tempfile.TemporaryDirectory(prefix="starter-queue-") as directory:
        stage = Path(directory)
        for name in ("application.py", "handler.py", "streaming_handler.py"):
            (stage / name).write_bytes((root / "examples/queue-worker" / name).read_bytes())
        (stage / "requirements.txt").write_text("# The builtin runtime supplies the SDK.\n")
        (stage / "main.py").write_text(
            f'''import runpod
app = runpod.App("{app_name}")
@app.queue(cpu="cpu3c-1-2", workers=(0, 1), idle_timeout=5)
def analyze_text(data: dict, delay_seconds: int = 0):
    import time
    if delay_seconds:
        time.sleep(min(delay_seconds, 15))
    from handler import handler
    return handler({{"input": data}})
@app.queue(cpu="cpu3c-1-2", workers=(0, 1), idle_timeout=5)
def stream_words(data: dict):
    from streaming_handler import handler
    yield from handler({{"input": data}})
''',
            encoding="utf-8",
        )
        http_source = (root / "examples/flash-api/main.py").read_text(encoding="utf-8")
        http_source = http_source.replace('app = runpod.App("starter-http")', "")
        with (stage / "main.py").open("a", encoding="utf-8") as source_file:
            source_file.write("\n" + http_source)
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "from runpod.rp_cli.main import run; run()",
                    "flash",
                    "deploy",
                    "--python-version",
                    "3.12",
                ],
                cwd=stage,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=420,
                env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"},
            )
            log_path = report_dir / "queue-deploy.log"
            log_path.write_text(
                (result.stdout + "\n" + result.stderr).replace(client.api_key, "[redacted]"),
                encoding="utf-8",
            )
            if result.returncode:
                raise RuntimeError(
                    "Queue app deploy failed; see " + str(log_path.relative_to(root))
                )
            environment = asyncio.run(sdk.get_environment_by_name(app_name, "default"))
            endpoints = environment["endpoints"]
            queue = next(row for row in endpoints if "analyze_text" in row["name"])
            streaming = next(row for row in endpoints if "stream_words" in row["name"])
            http = next(row for row in endpoints if "textapi" in row["name"].lower())
            record(
                "deploy real worker code through SDK artifact",
                status="passed",
                endpoint_ids=[row["id"] for row in endpoints],
            )
            endpoint_id = queue["id"]
            payload = {"input": {"data": {"text": "Build build ship", "top_k": 2}}}
            submitted = client.request("POST", f"/{endpoint_id}/run", api="jobs", payload=payload)
            final = wait_for_job(client, endpoint_id, submitted["id"], timeout=240)
            assert final["output"]["words"] == 3 and final["output"]["top_words"][0] == {
                "word": "build",
                "count": 2,
            }
            record(
                "cloud run/status and output acceptance", status="passed", job_id=submitted["id"]
            )
            invalid = client.request(
                "POST", f"/{endpoint_id}/run", api="jobs", payload={"input": {"data": {"text": ""}}}
            )
            deadline = time.monotonic() + 90
            while True:
                failed = client.request("GET", f"/{endpoint_id}/status/{invalid['id']}", api="jobs")
                if failed["status"] == "FAILED":
                    break
                if time.monotonic() > deadline:
                    raise TimeoutError("Invalid job did not reach FAILED")
                time.sleep(2)
            recovered = client.request(
                "POST", f"/{endpoint_id}/runsync", api="jobs", payload=payload, timeout=90
            )
            if recovered["status"] != "COMPLETED":
                recovered = wait_for_job(client, endpoint_id, recovered["id"], timeout=180)
            assert recovered["output"]["words"] == 3
            record("cloud invalid-input failure and runsync recovery", status="passed")
            stream_id = streaming["id"]
            job = client.request("POST", f"/{stream_id}/run", api="jobs", payload=payload)
            final = wait_for_job(client, stream_id, job["id"], timeout=240)
            chunks = client.request("GET", f"/{stream_id}/stream/{job['id']}", api="jobs")
            assert final["output"] == [
                {"index": 0, "word": "build", "count": 2},
                {"index": 1, "word": "ship", "count": 1},
            ]
            assert chunks.get("stream")
            health = client.request("GET", f"/{endpoint_id}/health", api="jobs")
            assert "workers" in health
            record("cloud streaming aggregate, stream retrieval, and health", status="passed")

            # Exercise the exact external-client cell against a production HTTP deployment.
            import requests

            service_url = f"https://{http['id']}.api.runpod.ai"
            deadline = time.monotonic() + 180
            while True:
                try:
                    response = requests.get(
                        service_url + "/health",
                        headers={"Authorization": "Bearer " + client.api_key},
                        timeout=30,
                    )
                    if response.status_code == 200 and response.json() == {"status": "ok"}:
                        break
                except requests.RequestException:
                    pass
                if time.monotonic() > deadline:
                    raise TimeoutError("Deployed HTTP service did not become ready")
                time.sleep(3)
            notebook = json.loads(
                (root / "notebooks/flash/08_http_api.ipynb").read_text(encoding="utf-8")
            )
            http_cell = next(
                cell
                for cell in notebook["cells"]
                if "external-http" in cell["metadata"].get("tags", [])
            )
            code = "".join(http_cell["source"]).replace(
                'ENDPOINT_URL = ""', f'ENDPOINT_URL = "{service_url}"'
            )
            exec(
                compile(
                    code.replace("CALL_HTTP = False", "CALL_HTTP = True"),
                    "live-notebook-http",
                    "exec",
                ),
                {},
            )
            record("exact notebook HTTP cell against deployed service", status="passed")

            scaling = {
                "workers": {"min": 0, "max": 1, "idleTimeout": 5},
                "scaling": {"type": "QUEUE_DELAY", "queueDelay": 4},
            }
            client.request("PATCH", f"/serverless/{endpoint_id}", payload=scaling)
            actual = client.request("GET", f"/serverless/{endpoint_id}")
            assert actual["workers"]["max"] == 1 and actual["scaling"]["type"] == "QUEUE_DELAY"
            record("REST v2 scaling patch and readback", status="passed")
            queued = client.request(
                "POST",
                f"/{endpoint_id}/run",
                api="jobs",
                payload={"input": {"data": {"text": "Cancellation test"}, "delay_seconds": 10}},
            )
            record("cancellation test job submitted", status="passed", job_id=queued["id"])
            client.request("POST", f"/{endpoint_id}/cancel/{queued['id']}", api="jobs")
            deadline = time.monotonic() + 30
            while True:
                final = client.request("GET", f"/{endpoint_id}/status/{queued['id']}", api="jobs")
                if final["status"] == "CANCELLED":
                    break
                if time.monotonic() > deadline:
                    raise TimeoutError("Cancellation did not reach a terminal cancelled state")
                time.sleep(1)
            assert final["status"] == "CANCELLED", final["status"]
            record("cloud queued-job cancellation", status="passed", job_id=queued["id"])
        finally:
            app = asyncio.run(sdk.get_app_by_name(app_name))
            if app is not None:
                cleanup = asyncio.run(delete_app(app_name, api=sdk))
                if cleanup.failures:
                    raise RuntimeError("Queue app cleanup failed: " + "; ".join(cleanup.failures))
            assert asyncio.run(sdk.get_app_by_name(app_name)) is None
            record("deployed queue app cleanup", status="passed", app_name=app_name)
