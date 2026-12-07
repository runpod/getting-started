<h1 align="center">Get started with Runpod</h1>

<p align="center">
  <strong>Learn locally. Make your first cloud request. Build something you can ship.</strong>
</p>

Twelve Jupyter notebooks that take you from Python on your laptop to an endpoint running on [Runpod](https://www.runpod.io), starting with no account, API key, GPU, or Docker. Every notebook starts with a working example, explains what goes in and what comes back, and ends with a small exercise to make it your own.

- **No account needed to begin.** Local examples run on your laptop with no API key, GPU, or Docker.
- **Safe by default.** Nothing touches the cloud until you switch it on, and every cloud step tells you what it may cost and how to clean up.
- **Pick your own route.** Follow a guided path or jump straight to the topic you need.

## Quick start

You need Git and Python 3.11–3.14 (3.12 recommended). In a terminal, paste:

```bash
git clone https://github.com/runpod/getting-started.git
cd getting-started
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -e ".[notebooks,dev]"
python -m ipykernel install --user --name runpod-starter --display-name "Runpod Starter"
python -m jupyterlab
```

Then open **[`notebooks/00_start_here.ipynb`](notebooks/00_start_here.ipynb)**, choose the **Runpod Starter** kernel, and run the cells top to bottom with **Shift+Enter**. VS Code's Jupyter extension works too.

Notebook 00 checks your setup, installs anything missing, and helps you save an API key safely when you're ready for cloud exercises.

## Choose your path

| I want to… | Follow | You'll end up with |
| --- | --- | --- |
| Get started from scratch | 00 → 01 → 04 → 05 → 11 | A custom worker, then a shipped and verified endpoint |
| Deploy a ready-made model or app | [Hub](https://docs.runpod.io/hub/overview) | A published project deployed to Serverless, with little setup |
| Call a hosted model with nothing to deploy | [Public Endpoints](https://docs.runpod.io/hub/public-endpoints) | Results from a model Runpod runs for you |
| Connect Runpod to my backend | 00 → 02 → 03 → 05 → 10 | Code that manages resources and handles job results |
| Run Python on a GPU | 00 → 07 → 08 | A remote GPU function and an HTTP service |
| Ship a custom worker | 00 → 04 → 05 → 06 → 09 → 10 → 11 | A packaged worker with an end-to-end check |

## All notebooks

Times are rough reading and exercise estimates. They don't include provisioning, image builds, or model downloads.

| # | Topic | Notebook | Level · Time |
| --- | --- | --- | --- |
| 00 | Setup | [Environment setup and login](notebooks/00_start_here.ipynb) | Beginner · 15 min |
| 01 | Orientation | [Choose your path](notebooks/01_choose_your_path.ipynb) | Beginner · 5 min |
| 02 | REST API | [Authentication, catalog, and inventory](notebooks/rest-api/02_inventory.ipynb) | Beginner · 15 min |
| 03 | Pods | [Pod lifecycle](notebooks/rest-api/03_pod_lifecycle.ipynb) | Intermediate · 20 min |
| 04 | Serverless | [Build and package a worker](notebooks/serverless/04_worker.ipynb) | Beginner · 25 min |
| 05 | Serverless | [Submit, poll, and cancel jobs](notebooks/serverless/05_jobs.ipynb) | Intermediate · 20 min |
| 06 | Serverless | [Streaming handlers](notebooks/serverless/06_streaming.ipynb) | Intermediate · 15 min |
| 07 | Flash | [Your first GPU function](notebooks/flash/07_gpu_function.ipynb) | Beginner · 20 min |
| 08 | Flash | [Load-balanced HTTP service](notebooks/flash/08_http_api.ipynb) | Intermediate · 20 min |
| 09 | Storage | [Volumes and S3](notebooks/storage/09_volumes_and_s3.ipynb) | Intermediate · 20 min |
| 10 | Operations | [Health, scaling, and failure handling](notebooks/operations/10_operations.ipynb) | Intermediate · 20 min |
| 11 | Capstone | [Ship and verify a text-analysis endpoint](notebooks/projects/11_ship_an_endpoint.ipynb) | Intermediate · 30 min |

## Using your Runpod account

When you're ready for live exercises, create a key at [Runpod Credentials → API Keys](https://console.runpod.io/user/credentials) and save it with notebook 00's hidden prompt. The SDK, the `rp` command-line tool, and this repo's helper all reuse it. `rp login` also works.

Cloud calls are off until you turn them on:

| Switch | What it allows |
| --- | --- |
| `LIVE = True` | Read-only requests to your account |
| `ALLOW_MUTATIONS = True` | Also create resources and submit jobs |

Flash notebooks use terminal commands (`rp flash dev`, `rp flash deploy`) instead. Those start remote work as soon as you run them. Deleting anything is always a separate, clearly labelled step, and cloud compute and retained storage can incur charges.

Optional resource IDs and storage settings can go in a local `.env` file. Copy `.env.example` to get started.

## What's inside

```text
notebooks/                 Guided tutorials, grouped by topic
examples/queue-worker/     A worker you can run locally, containerize, and deploy
examples/flash-gpu/        A self-contained GPU app
examples/flash-api/        A self-contained HTTP app
src/runpod_starter/        A small HTTP helper with timeouts and safety switches
```

The notebooks teach; the examples are code you can copy into your own project.

## Two Runpod APIs

| API | Base URL | Used for |
| --- | --- | --- |
| Resource API | `https://api.runpod.io/v2` | Pods, endpoint settings, catalog, volumes |
| Job API (queue endpoints) | `https://api.runpod.ai/v2/{endpoint_id}` | `/run`, `/runsync`, `/status/{job_id}`, `/stream/{job_id}` |
| Load-balancer endpoints | `https://{endpoint_id}.api.runpod.ai` | The HTTP routes your own service defines |

Queue endpoints use the Job API routes. Load-balancer endpoints call your service's own routes directly on their own URL, not the queue routes. HTTP services built with Flash use the URL and routes printed when you deploy them.

## Need help?

See [troubleshooting](docs/troubleshooting.md) for common errors and fixes. To improve these notebooks, read [contributing](CONTRIBUTING.md). Released under the [MIT license](LICENSE).
