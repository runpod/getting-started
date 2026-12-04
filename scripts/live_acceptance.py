"""Opt-in Runpod checks. Read credentials privately; use isolated names for cloud tests."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--api-key-file", type=Path, help="Private secret-delivery file; never committed"
    )
    parser.add_argument(
        "--flash", action="store_true", help="Run paid, temporary CPU HTTP and GPU examples"
    )
    parser.add_argument(
        "--queue",
        action="store_true",
        help="Deploy disposable queue/streaming workers and test job APIs",
    )
    parser.add_argument(
        "--infrastructure",
        action="store_true",
        help="Test disposable CPU/GPU Pods and a network volume",
    )
    parser.add_argument("--s3-access-key-file", type=Path)
    parser.add_argument("--s3-secret-key-file", type=Path)
    args = parser.parse_args()
    if args.api_key_file:
        os.environ["RUNPOD_API_KEY"] = args.api_key_file.read_text(encoding="utf-8").strip()
    sys.path.insert(0, str(ROOT / "src"))
    from runpod_starter import RunpodClient

    client = RunpodClient(live=True, allow_mutations=True)
    if not client.api_key:
        raise RuntimeError("Provide a key through the environment or --api-key-file.")
    run_id = uuid.uuid4().hex[:10]
    report_dir = ROOT / "artifacts" / "acceptance" / run_id
    report_dir.mkdir(parents=True, exist_ok=True)
    report = {"started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "checks": []}

    def record(name, **result):
        report["checks"].append({"name": name, **result})
        (report_dir / "live-results.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )
        print(json.dumps({"name": name, **result}), flush=True)

    for path, field, params in [
        ("/pods", "pods", None),
        ("/serverless", "endpoints", None),
        ("/catalog/gpus", "gpus", {"include": "AVAILABILITY", "product": "POD"}),
        ("/catalog/cpus", "cpus", {"include": "AVAILABILITY", "product": "SERVERLESS"}),
        ("/catalog/datacenters", "dataCenters", None),
        ("/network-volumes", "networkVolumes", None),
    ]:
        try:
            response = client.request("GET", path, params=params)
            rows = response.get(field)
            if not isinstance(rows, list):
                raise RuntimeError(
                    f"Expected the {field} response list; got fields {list(response)}"
                )
            saved = (
                response
                if path.startswith("/catalog/")
                else {
                    field: [
                        {
                            key: row.get(key)
                            for key in ("id", "name", "status", "gpu", "cpu", "workers")
                        }
                        for row in rows
                    ]
                }
            )
            (report_dir / (path.strip("/").replace("/", "-") + ".json")).write_text(
                json.dumps(saved), encoding="utf-8"
            )
            record("read " + path, status="passed", count=len(rows))
        except Exception as error:
            record(
                "read " + path,
                status="failed",
                error=str(error).replace(client.api_key, "[redacted]"),
            )
            raise

    from live_resource_checks import check_deployed_queue, check_infrastructure

    for enabled, name, check in [
        (
            args.queue,
            "queue acceptance",
            lambda: check_deployed_queue(client, ROOT, run_id, record, report_dir),
        ),
        (
            args.infrastructure,
            "infrastructure acceptance",
            lambda: check_infrastructure(client, ROOT, run_id, record, args),
        ),
    ]:
        if enabled:
            try:
                check()
            except Exception as error:
                record(
                    name, status="failed", error=str(error).replace(client.api_key, "[redacted]")
                )
    if not args.flash:
        if any(check["status"] == "failed" for check in report["checks"]):
            raise SystemExit(1)
        return

    for example, original_name in [("flash-api", "starter-http"), ("flash-gpu", "starter-gpu")]:
        app_name = f"{original_name}-test-{run_id}"
        resource_prefix = f"dev-{app_name}-"
        with tempfile.TemporaryDirectory(prefix="runpod-starter-") as directory:
            stage = Path(directory)
            for filename in ("main.py", "requirements.txt", ".runpodignore"):
                text = (ROOT / "examples" / example / filename).read_text(encoding="utf-8")
                if filename == "main.py":
                    text = text.replace(
                        f'runpod.App("{original_name}")', f'runpod.App("{app_name}")'
                    )
                (stage / filename).write_text(text, encoding="utf-8")
            print(
                f"Running actual {example} entrypoint with isolated app name {app_name}", flush=True
            )
            try:
                result = subprocess.run(
                    [
                        sys.executable,
                        "-c",
                        "from runpod.rp_cli.main import run; run()",
                        "flash",
                        "dev",
                        "main.py",
                        "--once",
                    ],
                    cwd=stage,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"},
                    timeout=420,
                )
                log = (result.stdout + "\n" + result.stderr).replace(client.api_key, "[redacted]")
                (report_dir / f"{example}.log").write_text(log, encoding="utf-8")
                record(
                    example,
                    status="passed" if result.returncode == 0 else "failed",
                    exit_code=result.returncode,
                    log=str((report_dir / f"{example}.log").relative_to(ROOT)),
                )
            except subprocess.TimeoutExpired:
                record(example, status="failed", error="Dev session exceeded 420 seconds")
            finally:
                # Only remove endpoints belonging to this unique test session.
                endpoints = client.request("GET", "/serverless")["endpoints"]
                owned = [
                    row for row in endpoints if row.get("name", "").startswith(resource_prefix)
                ]
                for endpoint in owned:
                    client.request("DELETE", f"/serverless/{endpoint['id']}")
                remaining = [
                    row["id"]
                    for row in client.request("GET", "/serverless")["endpoints"]
                    if row.get("name", "").startswith(resource_prefix)
                ]
                record(
                    example + " cleanup",
                    status="passed" if not remaining else "failed",
                    remaining_endpoint_ids=remaining,
                )
    if any(check["status"] == "failed" for check in report["checks"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
