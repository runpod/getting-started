# Contributing

Keep the notebooks useful as a starting point for an application. Add examples under the function they teach and link them from the catalog. Prefer one concrete workload and its real checks over a long untested feature list.

Write for people with different experience levels. Keep the main path short and welcoming, introduce unfamiliar terms where they become useful, and put deeper implementation details in optional sections. Experienced readers should be able to skim toward working code; newer readers should have enough context to follow it. Explain the reason for a step without repeating obvious instructions or talking down to the reader. Keep cost, permissions, and cleanup guidance specific to the action involved.

Notebook 00 owns shared environment setup and authentication. Keep its first checks usable before project dependencies are installed. Later notebooks use local files from this repository and saved credentials; link to notebook 00 for setup instead of repeating installation or cloning steps. Keep workload-specific requirements with their own tutorial. All REST examples must use v2.

Each notebook should include prerequisites, a learning objective, an offline example, an explicit live step, a meaningful expected result, cost/cleanup instructions, an exercise, and primary documentation links. Request-based notebooks start with `LIVE = False` and `ALLOW_MUTATIONS = False`. Terminal-based Flash notebooks declare that workflow in their metadata and explain that CLI commands independently start remote work; optional HTTP calls start with `CALL_HTTP = False`. Keep cloud commands in Markdown or behind explicit switches. Give destructive cleanup a separate cell with a blank target ID.

The `.ipynb` files are the editable source. Use standard Python cells rather than shell/IPython magics so cells can also be syntax-checked. Explain key permissions and save keys through a masked prompt and the SDK credential store; offer `rp login` as an alternative. Use environment secrets for CI. A local `.env` remains optional for resource IDs and unattended credentials. Do not commit private resource details, outputs, execution counts, or notebook checkpoints.

Before submitting changes:

```bash
python -m pip install -e ".[notebooks,dev]"
python -m unittest discover -s tests -v
python scripts/check_notebooks.py --execute
ruff check .
```

The validator checks notebook schemas, Python syntax, empty committed outputs, cloud switch defaults, local links, and offline execution. Execution uses the validator's Python interpreter and blocks outbound HTTP/network calls while permitting kernel loopback communication. Executed notebooks stay in memory and do not overwrite source files. Use `--allow-saved-outputs` while working if you want to keep local learning results; CI stays strict. The container CI job builds the real image and sends HTTP requests to its SDK server. Live Runpod checks are opt-in and never run in CI.

When a change affects cloud behavior, record the exact image/SDK revision and what was actually tested. Distinguish local workload, SDK local mode, image build, GPU execution, and Runpod end-to-end results. Update [sources](docs/sources.md) when API conventions change. Keep the SDK pin synchronized across the root project and examples. Do not claim benchmarks from synthetic timings or capacity from a historical catalog response.

## Verification and live checks

```bash
python -m unittest discover -s tests -v
python scripts/check_notebooks.py
python scripts/check_notebooks.py --execute
python scripts/check_worker_image.py --build
ruff check .
```

Results and their limits are in the [verification record](docs/verification.md); API sources are in [sources and version policy](docs/sources.md). After using the notebooks, add `--allow-saved-outputs` to notebook validation to keep your results on disk; CI keeps the strict empty-output check. The image check needs a running Docker engine and creates no cloud resources. Cloud tests never run in CI.

For paid acceptance checks with your configured API key, use `python scripts/live_acceptance.py --flash --queue --infrastructure`. It creates uniquely named test resources and removes them afterward. S3 testing also accepts `--s3-access-key-file` and `--s3-secret-key-file`; otherwise that check is recorded as not run. Reports go to the ignored `artifacts/acceptance/` directory. Check the final cleanup results if a run is interrupted.
