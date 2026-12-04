# A custom queue worker

This CPU workload counts Unicode word tokens, normalizes case, and returns deterministic top words. It is small enough to understand before replacing `analyze` with model inference. It does not demonstrate GPU inference.

Input: `{"input":{"text":"Build on Runpod. Build something useful.","top_k":3}}`.
Expected output: `words=6`, `unique_words=5`, first top word `{"word":"build","count":2}`. Ties sort alphabetically. Invalid input raises `ValueError`, which the worker SDK reports as a failed job.

From this directory, after installing the repository environment:

```bash
python handler.py
```

The SDK reads the included `test_input.json`, so the same command works in PowerShell, Bash, and other shells. This starts local test mode without an endpoint ID. Look for a successful job result with `words=6` and `unique_words=5`.

## Deploy from GitHub (recommended first deployment)

Runpod can build this worker straight from a GitHub repository, so you need no Docker install and no registry. Reference: [GitHub integration](https://docs.runpod.io/serverless/workers/github-integration).

1. Fork this repository to your own GitHub account. The console only lists repositories you own, forked, or that belong to your organizations, and one Runpod account can link one GitHub account.
2. In the [console settings](https://console.runpod.io/user/settings), open **Connections**, click **Connect** on the GitHub card, authorize, choose which repositories Runpod can read, and save.
3. In **Serverless**, click **New Endpoint** and choose your fork under **Import Git Repository**. Set **Branch** to `main` and **Dockerfile Path** to `examples/queue-worker/Dockerfile`. Click **Next**.
4. Set **Endpoint Type** to Queue, name the endpoint, keep minimum/active workers at 0 and maximum at 1, and click **Deploy Endpoint**. Runpod's docs name **GPU Configuration** as the hardware field for this flow and do not mention CPU workers there; the code needs no GPU, and the exact worker choice is recorded in `docs/verification.md` once tested. Watch the **Builds** tab until it reads Completed. Open the build logs if it fails.
5. Submit the included test input. The request body is exactly `test_input.json`:

   ```json
   {"input": {"text": "Build on Runpod. Build something useful.", "top_k": 3}}
   ```

   Open your endpoint in the [console](https://console.runpod.io/serverless), select the **Requests** tab, replace the default test request with this body, and click **Run**. The first run can take a few minutes while a worker starts.
6. Check the response: the output pane should show `"status": "COMPLETED"` with `"words": 6`, `"unique_words": 5`, and `{"word": "build", "count": 2}` as the first top word.
7. Clean up, whether the run succeeded, the build or request failed, or you are abandoning the exercise: in **Serverless**, click the three dots on the test endpoint, choose **Delete Endpoint**, and type the endpoint name to confirm. Deletion is permanent and cancels queued or in-progress jobs. Confirm the endpoint is gone from your endpoint list; a failed build can still leave one behind. Pushing commits does not redeploy an endpoint; create a new GitHub release to update one.

**Build context caveat.** The `Dockerfile` copies `requirements.txt` and the Python files from its own folder, so the build context must be `examples/queue-worker`. Runpod's documentation names the **Dockerfile Path** field but does not say how the build context is chosen for a Dockerfile in a subfolder, and this path has not yet been run against a live account (see `docs/verification.md`). If the build fails at `COPY requirements.txt`, the context is the repository root. Use the Docker Hub path below, or copy this folder's contents to the root of a new repository and leave **Dockerfile Path** at its default.

Images built this way are for Runpod only, builds that need a GPU while building are unsupported, and a Docker build step is limited to 30 minutes.

## Alternative: build and publish with Docker Hub

1. Install and start Docker Desktop (Linux containers), or use an existing Linux Docker engine. Run `docker version` to check that both client and server are available. On a Windows machine with Docker installed inside WSL, run these Docker commands in that WSL terminal.
2. Open this repo's `examples/queue-worker` folder in the terminal. Create a Docker Hub account if needed, then create a repository named `runpod-text` under your account. Choose its visibility deliberately: the image contains your application code. A private repository also needs registry credentials configured on Runpod.
3. Replace `YOUR_DOCKERHUB_USERNAME` below with your Docker Hub username, then build and test:

```bash
docker build --platform linux/amd64 -t YOUR_DOCKERHUB_USERNAME/runpod-text:0.1.0 .
docker run --rm YOUR_DOCKERHUB_USERNAME/runpod-text:0.1.0
```

4. Check that the container returns the same six-word result as the local Python command. From the repo root, `python scripts/check_worker_image.py --image YOUR_DOCKERHUB_USERNAME/runpod-text:0.1.0` also checks invalid-input recovery, concurrent requests, and streaming through the actual container's SDK server.
5. Sign in and upload the image:

```bash
docker login
docker push YOUR_DOCKERHUB_USERNAME/runpod-text:0.1.0
```

6. The push prints a `sha256:…` digest. In notebook 04, set `endpoint_payload["image"]` to `YOUR_DOCKERHUB_USERNAME/runpod-text@sha256:YOUR_DIGEST` (or use the tag while iterating). This identifies the exact image Runpod should pull.

Other registries work too; use their repository name and login flow. Keep registry credentials out of the Dockerfile. [Docker's build-and-share guide](https://docs.docker.com/get-started/tutorials/run-an-app/) covers the underlying commands.

## Run it on Runpod

Create a **queue-based** endpoint in the Runpod console with this image, CPU workers (the workload needs no GPU), **minimum 0**, **maximum 1**, and an idle timeout of 5 seconds. CPU availability varies by datacenter. Set registry credentials on Runpod for a private image. No HTTP port is required. The default command starts `handler.py`; for streaming, use the command `python -u streaming_handler.py` on a separate test endpoint.

Then use notebooks 05 and 11 to submit the input and check the actual output. Notebook 04 also shows the current REST v2 endpoint-create payload. Inspect job/worker logs for failures, and delete the disposable endpoint after testing. Retained volumes are billed separately.

For local streaming checks, use notebook 06 or the repository's SDK streaming-runner test (`python -m unittest discover -s tests -v` from the root). In SDK 2.2.1, `python streaming_handler.py` in simple local-input mode calls the non-generator runner and rejects generator output. The deployed queue worker uses the SDK's separate streaming path. The test exercises that runner locally; cloud streaming still needs an opt-in endpoint test.

For an ML workload, load the model once per worker, select a compatible CUDA/PyTorch base image and host CUDA floor, validate VRAM with representative inputs, and return object-storage references for large outputs. This CPU image deliberately contains no CUDA stack.
