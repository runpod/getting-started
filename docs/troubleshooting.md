# Troubleshooting

Find your symptom, try the fix, and rerun the cell that failed.

## Setup

| Problem | Fix |
| --- | --- |
| `ModuleNotFoundError` in a notebook | Run the install step in notebook 00, then pick the same **Runpod Starter** kernel in every notebook. |
| "Open this notebook inside the starter repository" | Launch Jupyter from this repository's folder and open notebooks from there. |
| `runpod.App` is missing | An older Runpod SDK is installed. Run notebook 00's install step in the active kernel. |
| `LIVE` changed but requests are still blocked | Rerun the first cell so it creates a new client with your new settings. |

## API key and login

| Problem | Fix |
| --- | --- |
| "No credentials" | Save a key with notebook 00's hidden prompt, then rerun the setup cell. |
| `rp login` prints nothing | It may be waiting on a browser step. Press Ctrl+C and save your key from notebook 00 instead. |
| Your saved key seems ignored | A `RUNPOD_API_KEY` environment variable or `.env` entry takes priority. Remove the old value and rerun the setup cell. |
| Named profile not found | Set `RUNPOD_PROFILE` to the name you used with `rp login --profile NAME`. |
| CLI hangs silently on Windows while REST calls work | Run `python -m pip uninstall aiodns` in your environment, then restart the CLI. |
| `charmap` encoding error in CLI output | Set `PYTHONUTF8=1` before running the command. |

## Errors from Runpod

| Code | What it usually means |
| --- | --- |
| **401** | The key is wrong, disabled, or sent to the wrong host. |
| **403** | The key lacks permission. Reads need read access, creating needs write access, and running jobs needs access to that endpoint. Grant just what you need. |
| **404** | Check the URL, resource ID, and that the resource still exists. Job results expire after a while. |
| **400 / 422** | The request body is invalid. Compare it with the [API reference](https://docs.runpod.io/api-reference-v2/overview). |
| **429** | You're sending requests too fast. Wait and retry reads; don't blindly repeat writes. |
| Request timed out | Check the console before retrying. The request may have gone through. |

## Jobs and workers

| Problem | Fix |
| --- | --- |
| Polling stopped | Stopping the wait doesn't cancel the job. Keep its ID, then check or cancel it. |
| Job stays queued | Check endpoint limits, GPU availability, image startup time, and worker logs. |
| Worker exits right away | Run the image locally first. Check its dependencies, start command, and memory. |
| Streaming fails with "generator is not JSON serializable" when run locally | Local direct mode doesn't stream. Use the local generator cell in notebook 06, then test on a deployed endpoint. |
| GPU example says CUDA isn't available | It deliberately refuses to fall back to CPU. Confirm the Pod or worker has a compatible GPU. |
| `rp flash` command not recognized | Run `rp flash --help`. These examples use the `runpod` package, not the older standalone Flash CLI. |

## Pods: 502, SSH, and Jupyter

Check these first, in order, before restarting or recreating a Pod.

### A 502 when opening a Pod's web address

1. Check what the Pod is meant to do. If your workload needs a GPU (for example a GPU Pod that was resumed in zero-GPU mode), open the Pod's settings and confirm a GPU is attached; a count of 0 means GPU-dependent web interfaces will not work even if they look enabled. A CPU Pod can serve an HTTP app without a GPU, so for those skip this step and start with the checks below. See [troubleshooting 502 errors](https://docs.runpod.io/pods/troubleshooting/troubleshooting-502-errors).
2. A Pod that says "Running" may still be starting its service. Check the Telemetry tab and wait a few minutes.
3. Read the Pod logs for errors from the service you expect to be listening.
4. Confirm the port is exposed as an HTTP port and that the service binds to `0.0.0.0`, not `localhost` or `127.0.0.1`. The address looks like `https://POD_ID-PORT.proxy.runpod.net`. See [expose ports](https://docs.runpod.io/pods/configuration/expose-ports).
5. For an official template, follow the template's README. If 502s continue, contact support with the Pod ID.

### SSH won't connect

1. Check that the **public** key (the `.pub` file, starting with `ssh-ed25519` or similar, not the fingerprint) is registered in your Runpod credentials. See [SSH](https://docs.runpod.io/pods/configuration/use-ssh).
2. Copy the command from the Pod's **Connect** tab instead of typing it. Basic SSH goes through `ssh.runpod.io`; copying files needs the "SSH over exposed TCP" command.
3. A password prompt usually means the key was not recognized. Check the `-i` path, that the private key file is not readable by other users, and any `IdentityFile` in `~/.ssh/config`.
4. Over exposed TCP, the Pod needs TCP port 22 exposed and an SSH daemon running. Official templates have this; custom images need OpenSSH installed and started.
5. Only if the checks above do not help, and your key was added after the Pod was created, a new Pod (or a reset, if the console offers one) may be needed to pick it up. A reset can wipe files on the container disk, so first copy anything you need to a network volume or external storage. A Pod volume disk (`/workspace`) is not guaranteed to survive a reset either; verify before relying on it.

### Jupyter won't connect or shows a blank page

1. Wait a minute or two after "Initializing", then hard refresh (Cmd/Ctrl+Shift+R) or try a private window. See [JupyterLab blank page](https://docs.runpod.io/pods/troubleshooting/jupyterlab-blank-page).
2. Check the Pod logs for Jupyter listening on port 8888. Runpod only health-checks port 8888.
3. In your own template, expose `8888/http` and start Jupyter bound to `0.0.0.0`. Notebook 03's `startJupyter` only works on images that support it.
4. If the Pod has been restarted several times without success, the template or start command is the likely cause.

More on storage and cost: [Pod management](https://docs.runpod.io/pods/manage-pods#stop-a-pod) explains what stopping and terminating keep.

## Storage

| Problem | Fix |
| --- | --- |
| S3 sign-in fails | Use Runpod S3 keys (not your API key), the exact datacenter endpoint and region, and the network volume ID as the bucket name. |
| Data vanished after stopping a Pod | Stopping clears the container disk; `/workspace` (the Pod volume disk) is kept and still billed. Terminating deletes the Pod volume disk. Only a network volume survives both. |
| Data vanished from a worker | Worker disks are temporary. Save results to a network volume or external storage first. |

## If an exercise is interrupted

1. Find the resource and job IDs the notebook printed.
2. In the [Runpod console](https://console.runpod.io), check for unfinished jobs, workers kept warm, running Pods, and retained storage.
3. Delete only what you created for that exercise. A delete request being accepted doesn't prove the resource is gone, so confirm in the console.

Keep API keys, private prompts, and signed URLs out of notebook outputs you plan to share.
