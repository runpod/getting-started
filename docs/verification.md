# Verification record

Checked on **2026-11-12**, with Python **3.14.7** on Windows, Python **3.12** in the Linux worker image, Docker **29.7.2** through WSL, and `runpod==2.2.1`.

| Stage | Evidence |
| --- | --- |
| Authored | 12 functional notebooks, reusable queue/streaming worker, GPU SDK app, HTTP SDK app, onboarding and cleanup instructions |
| Static validation | Passed for all 12 notebooks: schemas, Python syntax, local links, default action switches, terminal/request workflow distinction; Ruff and Git whitespace checks passed |
| Offline notebook execution | All 12 passed with fresh kernels and outbound Python HTTP/socket calls blocked; sources were not overwritten |
| Local regression and integration tests | **39 passed**, including the setup shortcut, editable playground, missing endpoint ID, catalog summary, credential reuse over actual loopback HTTP, cancellation races, and the SDK's real HTTP worker process |
| SDK local mode | Queue and streaming entrypoints passed over real local HTTP, including invalid-input recovery and eight concurrent requests. Simple local-input mode still does not route generators in SDK 2.2.1 |
| API/reference checks | Pod, endpoint, and volume create payloads passed JSON Schema validation against the downloaded live v2 OpenAPI spec; 23 official documentation links were reachable |
| Image build and execution | **Passed.** Built the actual Dockerfile for Linux/amd64, ran its default command, and tested queue/streaming through the container's real HTTP server. Image ID: `sha256:0e3de3e3cbafe3bcb57f35c92ffcdc9fa3a0dc729c4d4f7f6afa8ad5d312ef7b` |
| Flash HTTP app | **Passed on Runpod.** Actual example entrypoint checked `/health` and `/analyze`; the exact notebook external-HTTP cell also passed against a production deployment |
| Flash GPU app | **Passed on Runpod RTX 4090.** Actual example returned `357389824` for 1,024 squared integers and checked it against the independent formula |
| Queue and streaming on Runpod | **Passed.** Deployed the real worker modules through an SDK artifact; checked `/run`, `/status`, `/runsync`, `/stream`, `/health`, invalid-input recovery, and `/cancel` reaching `CANCELLED` |
| Endpoint configuration | **Passed.** REST v2 scaling patch accepted and settings confirmed by readback |
| Pod lifecycle | **Passed.** CPU Pod ran the real worker workload, survived stop/start, and read the retained output. The GPU Pod payload from notebook 03 also ran its CUDA calculation on an RTX 4090 |
| Storage | **Passed.** Created and mounted a disposable network volume, verified persistence, uploaded/downloaded/deleted a real S3 object, then deleted the volume |
| Cleanup | Test containers removed locally; disposable endpoints/apps, CPU/GPU Pods, and network volumes removed on Runpod. See the final cleanup audit in local artifacts |

The GitHub Actions workflow defines offline checks on Linux and Windows with Python 3.12 and 3.14, plus a Linux Docker job. Hosted CI has not been run in this workspace. Cloud acceptance remains an opt-in command and can incur charges.

Notebook execution used fresh in-memory copies to preserve user-generated results on disk. The strict empty-output check remains available for publishing; `--allow-saved-outputs` was used for the working notebooks here. Key-saving regression tests used synthetic values and temporary credential files; cloud tests used privately supplied credentials without saving them in notebook source or the user's SDK profile.

## Issues found by actual execution

- The optional `aiodns` backend timed out on this Windows network while the standard resolver worked. Removing that optional package from the project environment fixed SDK connectivity; `pip check` still passed. The troubleshooting guide records the workaround.
- Captured Windows CLI output needed UTF-8 to render the SDK's status symbols. The live runner now sets that explicitly.
- A newly created Pod's exec path briefly returned 404 during startup. The readiness check now waits before treating that startup response as a failure.
- Container HTTP connections can reset while the server starts. The container test now handles that readiness transition.
- A paused endpoint was unsuitable for the cancellation test. The final test used a delayed job, and the notebook now explains a conflict when a short job has already completed.

## Evidence and remaining limits

Local reports are under the ignored `artifacts/acceptance/` directory. Successful Flash dev execution is recorded in `7a305b4caf/live-results.json`; Pod/storage acceptance is in `845dea5198/live-results.json`; the final production HTTP/queue/streaming/scaling/cancellation run is in `39c163a923/live-results.json`. Failed earlier runs are retained separately rather than overwritten. `container-results.json` and `cleanup-audit.json` record the image and final cleanup.

The custom Docker image was built and exercised locally. The same worker modules were deployed through the SDK for cloud acceptance; publishing/pulling this particular image through an external registry was not exercised. The Jupyter UI and different API-key permission combinations were not automated. No performance benchmark or capacity guarantee is claimed.

## Pending: GitHub-to-Serverless smoke test

**Status: not yet run.** The GitHub deployment path in notebook 04 and `examples/queue-worker/README.md` was checked against the published Runpod documentation only; no live Runpod account was used and nothing was deployed. Two facts are undocumented and must be verified live:

- **Build context.** Runpod's docs define the **Dockerfile Path** field but do not say how the build context is chosen for a Dockerfile in a subfolder. The Dockerfile needs `examples/queue-worker` as its context.
- **CPU workers.** The docs name only **GPU Configuration** for the Import Git Repository flow. Whether a CPU worker can be chosen there is unconfirmed.

Steps (use a disposable endpoint; min workers 0, max 1):

1. Fork the repository, push the commit to test, and connect GitHub under Runpod **Settings → Connections**.
2. In **Serverless → New Endpoint → Import Git Repository**, pick the fork, branch `main`, **Dockerfile Path** `examples/queue-worker/Dockerfile`, **Endpoint Type** Queue. Note whether CPU workers are offered.
3. Click **Deploy Endpoint** and watch the **Builds** tab. Pass: status reaches Completed. Record whether `COPY requirements.txt` succeeded (context `examples/queue-worker`) or failed (context repository root); if it failed, update both guides.
4. Open the endpoint's **Requests** tab, enter the contents of `examples/queue-worker/test_input.json`, click **Run**. Pass: `"status": "COMPLETED"`, `words` 6, `unique_words` 5, first top word `build` with count 2.
5. Always delete the disposable endpoint, even if the build or request failed or you stop early: from the three-dots menu choose **Delete Endpoint** and type the endpoint name. Pass: the endpoint no longer appears in the Serverless list. Record a failed or abandoned run in the table too.
6. Fill in the record below, then remove the "pending" wording in notebook 04 and the worker README and write the exact worker choice into both guides.

| Item | Result |
| --- | --- |
| Tested commit (full SHA) | _not yet run_ |
| Tested on (date) | _not yet run_ |
| Build completed | _not yet run_ |
| Build context | _not yet run_ |
| CPU workers offered in Import Git Repository | _not yet run_ |
| Worker choice used | _not yet run_ |
| `test_input.json` → 6 words, 5 unique, top word `build` ×2 | _not yet run_ |
| Endpoint deleted and absent from list | _not yet run_ |
