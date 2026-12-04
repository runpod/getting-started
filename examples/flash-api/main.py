"""A small stateless HTTP service, run with rp flash dev main.py."""

import runpod

app = runpod.App("starter-http")


@app.api(cpu="cpu3c-1-2", workers=(0, 1), idle_timeout=5)
class TextAPI:
    @runpod.get("/health")
    async def health(self):
        return {"status": "ok"}

    @runpod.post("/analyze")
    async def analyze(self, body: dict):
        import re

        text = body.get("text")
        if not isinstance(text, str) or not text.strip() or len(text) > 100_000:
            raise ValueError("text must contain 1 to 100,000 characters")
        words = re.findall(r"\b\w+\b", text.casefold())
        return {"words": len(words), "unique_words": len(set(words))}


@runpod.local_entrypoint
def main():
    print(TextAPI.get("/health"))
    result = TextAPI.post("/analyze", {"text": "Build build ship"})
    assert result == {"words": 3, "unique_words": 2}, result
    print(result)
