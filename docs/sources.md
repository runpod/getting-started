# Sources and version policy

Reference check: **2026-11-12**. Package target: **Runpod SDK 2.2.1**. REST resource examples use v2, checked against the live OpenAPI schema. This is an independently authored starter; API behavior remains defined by Runpod's documentation and implementation.

| Topic | Primary reference |
| --- | --- |
| Platform concepts | [Concepts](https://docs.runpod.io/get-started/concepts) |
| API-key creation and permission choices | [Manage credentials](https://docs.runpod.io/get-started/credentials) |
| SDK installation and first remote function | [SDK quickstart](https://docs.runpod.io/sdk/quickstart) |
| Flash migration | [Migrate from Flash](https://docs.runpod.io/sdk/migrate-from-flash) |
| SDK queue, HTTP, and app structure | [Build an app](https://docs.runpod.io/sdk/apps/build-app) |
| Resource parameters and units | [Parameters](https://docs.runpod.io/sdk/configuration/parameters) |
| CLI commands and teardown | [CLI reference](https://docs.runpod.io/sdk/cli) |
| Resource REST API | [API v2](https://docs.runpod.io/api-reference-v2/overview), [OpenAPI JSON](https://api.runpod.io/v2/openapi.json) |
| Pod create and actions | [Create a Pod](https://docs.runpod.io/api-reference-v2/pods/create-a-pod) |
| Endpoint create | [Create an endpoint](https://docs.runpod.io/api-reference-v2/serverless/create-a-serverless-endpoint) |
| Deploy a worker from GitHub | [GitHub integration](https://docs.runpod.io/serverless/workers/github-integration) |
| Pod stop and terminate behavior | [Manage Pods](https://docs.runpod.io/pods/manage-pods#stop-a-pod) |
| Pod 502, SSH, and Jupyter checks | [502 errors](https://docs.runpod.io/pods/troubleshooting/troubleshooting-502-errors), [SSH](https://docs.runpod.io/pods/configuration/use-ssh), [expose ports](https://docs.runpod.io/pods/configuration/expose-ports), [JupyterLab blank page](https://docs.runpod.io/pods/troubleshooting/jupyterlab-blank-page) |
| Hub and Public Endpoints | [Hub](https://docs.runpod.io/hub/overview), [Public Endpoints](https://docs.runpod.io/hub/public-endpoints) |
| Handler and streaming contracts | [Handlers](https://docs.runpod.io/serverless/workers/handler-functions) |
| SDK local worker mode | [Local testing](https://docs.runpod.io/serverless/development/local-testing) |
| Queue submit, status, stream, cancel, health | [Operation reference](https://docs.runpod.io/serverless/endpoints/operation-reference) |
| Network-volume S3 contract | [S3 API](https://docs.runpod.io/storage/s3-api) |

The standalone Flash package was deprecated on October 29, 2026. New Flash examples use `runpod.App` and the `rp flash` CLI from `runpod` 2.x. Legacy `runpod.Endpoint` job clients and `runpod.serverless.start` worker entrypoints continue to serve their own roles; do not confuse them with the former Flash decorator.

Interactive onboarding links to API-key creation, explains permission choices, and uses a masked prompt to save the key through the SDK's credential writer. `rp login` is an optional alternative using the same store. The REST helper reads saved credentials through the pinned SDK's `get_credentials` function, rather than maintaining a separate credentials-file parser. Precedence is an explicit client key, then non-empty `RUNPOD_API_KEY`, then the saved `RUNPOD_PROFILE` (or `default`). Recreate the client after saving or changing credentials. Environment-based credentials remain available for CI and unattended integrations.

Notebook REST examples target v2 only. The [official migration notice](https://docs.runpod.io/api-reference-v2/migrate-from-v1) says the legacy resource API is deprecated and retires on November 15, 2026. Its URLs are rejected by notebook validation.

Pin the SDK so tutorials do not silently change under readers. When upgrading, update the root project and all example requirements together, check CLI help and current docs, run offline validation, and execute opt-in cloud acceptance on disposable resources before claiming end-to-end compatibility. Notebook HTTP requests expose payloads directly so API changes remain visible.

GPU types, CPU flavors, placement, image tags, storage tiers, and prices are not permanent promises. Treat suggested resource values as starting points and re-check the live catalog and the chosen image's documentation. This repository does not publish static price or capacity claims. Dependency ranges for notebook tooling are bounded by major version; use a deployment lockfile and image digest for an application that needs a fully reproducible environment.
