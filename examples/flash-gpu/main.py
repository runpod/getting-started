"""Run with: rp flash dev main.py (uses paid remote compute)."""

import runpod

app = runpod.App("starter-gpu")


@app.queue(gpu="4090", workers=(0, 1), idle_timeout=5)
def sum_squares(count: int = 1024):
    import torch

    if type(count) is not int or not 1 <= count <= 100_000:
        raise ValueError("count must be an integer between 1 and 100,000")
    if not torch.cuda.is_available():
        raise RuntimeError("This example requires a CUDA GPU; refusing to fall back to CPU")
    values = torch.arange(count, dtype=torch.float64, device="cuda")
    return {
        "count": count,
        "sum_squares": values.square().sum().item(),
        "device": torch.cuda.get_device_name(0),
    }


@runpod.local_entrypoint
def main():
    count = 1024
    result = sum_squares.remote(count)
    expected = (count - 1) * count * (2 * count - 1) // 6
    assert result["sum_squares"] == expected, result
    print(result)
