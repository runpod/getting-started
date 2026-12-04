# A load-balanced HTTP app

Complete notebook 00's environment and API-key setup, then run this command from this directory. The key must permit app deployment; Read Only or endpoint-only access is insufficient.

```bash
rp flash dev main.py
```

The entrypoint checks `/health` and sends `{"text":"Build build ship"}` to `/analyze`. CPU workers scale from zero to one; the session uses billable remote compute. There is no queue `input` envelope on these routes. Worker-local state is disposable and is not shared between workers.

The SDK route methods are the simplest dev client. For external HTTP clients, use the endpoint URL printed by your deployment, attach the required Bearer authorization, and send JSON directly to `/analyze`. Keep the API key in your backend, never in a browser or mobile bundle. Check the SDK's current HTTP error behavior before designing a public API; this example raises validation errors and does not promise a stable public error schema.

```bash
rp flash deploy
rp flash app list
rp flash undeploy --app starter-http
```

Stop a dev session with Ctrl-C and verify temporary endpoints are removed. A deployed app persists until undeployed. See notebook 08 for routing and a local contract exercise.
