"""Runpod queue adapter; importing this module never starts a worker."""

from application import analyze


def handler(job):
    data = job.get("input")
    if not isinstance(data, dict):
        raise ValueError("job.input must be an object")
    return analyze(data.get("text"), data.get("top_k", 3))


if __name__ == "__main__":
    import runpod

    runpod.serverless.start({"handler": handler})
