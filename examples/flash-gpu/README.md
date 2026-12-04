# A Flash GPU function with the current SDK

Complete notebook 00's environment and API-key setup, then run this command in this directory. The key must permit app deployment; Read Only or endpoint-only access is insufficient.

```bash
rp flash dev main.py
```

This provisions paid remote compute. The app requests one RTX 4090 worker, scales from zero to one, and returns the sum of squared integers plus the actual device name. PyTorch is supplied by the SDK GPU runtime. Imports stay inside the remote body, so a local GPU/PyTorch installation is unnecessary. Change the GPU only after checking current capacity and memory requirements.

The entrypoint checks the result against an exact formula. The notebook performs only the CPU reference calculation until you run the CLI command yourself. Stop the dev session with Ctrl-C and verify its temporary endpoints are removed in the console.

For production, from this directory:

```bash
rp flash deploy
rp flash app list
rp flash undeploy --app starter-gpu
```

Deployment persists beyond the terminal session. Check the installed CLI with `rp flash --help` when upgrading. Keep worker dependencies and app deployment files together when copying this example.
