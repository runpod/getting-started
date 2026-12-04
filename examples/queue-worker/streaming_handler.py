"""Yield real incremental output; aggregate for the final job result."""

from application import analyze


def handler(job):
    data = job.get("input")
    if not isinstance(data, dict):
        raise ValueError("job.input must be an object")
    result = analyze(data.get("text"), data.get("top_k", 3))
    for index, item in enumerate(result["top_words"]):
        yield {"index": index, **item}


if __name__ == "__main__":
    import runpod

    runpod.serverless.start({"handler": handler, "return_aggregate_stream": True})
