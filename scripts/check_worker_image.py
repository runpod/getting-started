"""Build/test the real Linux worker image, including queue and streaming HTTP entrypoints."""

import argparse
import json
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def docker(*arguments, timeout=180):
    return subprocess.run(
        ["docker", *arguments],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
        timeout=timeout,
    ).stdout.strip()


def post(url, data):
    request = urllib.request.Request(
        url,
        data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="runpod-starter-queue:acceptance")
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()
    if args.build:
        subprocess.run(
            [
                "docker",
                "build",
                "--platform",
                "linux/amd64",
                "-t",
                args.image,
                str(ROOT / "examples/queue-worker"),
            ],
            check=True,
            timeout=600,
        )
    image_id = docker("image", "inspect", "--format", "{{.Id}}", args.image)
    docker("run", "--rm", args.image)
    checks = ["actual default image entrypoint"]
    for handler in ("handler.py", "streaming_handler.py"):
        name = "starter-image-test-" + uuid.uuid4().hex[:10]
        try:
            docker(
                "run",
                "--detach",
                "--rm",
                "--name",
                name,
                "--publish",
                "127.0.0.1::8000",
                args.image,
                "python",
                "-u",
                handler,
                "--rp_serve_api",
                "--rp_api_host",
                "0.0.0.0",
            )
            port = docker("port", name, "8000/tcp").rsplit(":", 1)[1]
            url = f"http://127.0.0.1:{port}"
            deadline = time.monotonic() + 40
            while True:
                try:
                    with urllib.request.urlopen(url + "/openapi.json", timeout=1):
                        break
                except OSError:
                    if time.monotonic() > deadline:
                        raise TimeoutError("Container worker did not become HTTP ready") from None
                    time.sleep(0.2)
            if handler == "handler.py":
                failed = post(url + "/runsync", {"input": {"text": ""}})
                assert failed["status"] == "FAILED"
                expected = {
                    "characters": 16,
                    "words": 3,
                    "unique_words": 2,
                    "top_words": [{"word": "build", "count": 2}, {"word": "ship", "count": 1}],
                }

                def submit(_):
                    result = post(
                        url + "/runsync", {"input": {"text": "Build build ship", "top_k": 2}}
                    )
                    assert result["status"] == "COMPLETED" and result["output"] == expected
                    return result["id"]

                with ThreadPoolExecutor(max_workers=4) as pool:
                    ids = list(pool.map(submit, range(8)))
                assert len(set(ids)) == 8
                checks.append("container HTTP: invalid input, recovery, 8 isolated jobs")
            else:
                job = post(url + "/run", {"input": {"text": "ship ship build", "top_k": 2}})
                stream = post(url + "/stream/" + job["id"], {})
                assert stream["status"] == "COMPLETED"
                assert stream["stream"] == [
                    {"output": {"index": 0, "word": "ship", "count": 2}},
                    {"output": {"index": 1, "word": "build", "count": 1}},
                ]
                checks.append("container HTTP: real SDK streaming handler")
        finally:
            docker("rm", "--force", name)
    report = {
        "image": args.image,
        "image_id": image_id,
        "status": "passed",
        "checks": checks,
        "test_containers_remaining": 0,
    }
    output = ROOT / "artifacts/acceptance/container-results.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
