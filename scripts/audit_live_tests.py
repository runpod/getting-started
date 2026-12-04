"""Check that resources from this repo's recorded live test runs are gone."""

import argparse
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-key-file", type=Path)
    args = parser.parse_args()
    if args.api_key_file:
        os.environ["RUNPOD_API_KEY"] = args.api_key_file.read_text(encoding="utf-8").strip()
    from runpod_starter import RunpodClient

    client = RunpodClient(live=True, allow_mutations=True)
    run_ids = set()
    for path in (ROOT / "artifacts/acceptance").glob("*/live-results.json"):
        if re.fullmatch(r"[0-9a-f]{10}", path.parent.name):
            run_ids.add(path.parent.name)

    def owned(row):
        name = row.get("name", "")
        return name.startswith(("starter-", "dev-starter-")) and any(
            run_id in name for run_id in run_ids
        )

    remaining = {}
    counts = {}
    for path, field in [
        ("/pods", "pods"),
        ("/serverless", "endpoints"),
        ("/network-volumes", "networkVolumes"),
    ]:
        rows = client.request("GET", path, params={"limit": 1000})[field]
        counts[field] = len(rows)
        remaining[field] = [{"id": row["id"], "name": row["name"]} for row in rows if owned(row)]
    result = {
        "status": "passed" if not any(remaining.values()) else "failed",
        "remaining_test_resources": remaining,
        "account_resource_counts": counts,
    }
    report = ROOT / "artifacts/acceptance/cleanup-audit.json"
    report.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    if result["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
