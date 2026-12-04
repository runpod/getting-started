"""The useful workload, with no dependency on Runpod or a GPU."""

import re
from collections import Counter


def analyze(text, top_k=3):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("text must be a non-empty string")
    if len(text) > 100_000:
        raise ValueError("text must be at most 100,000 characters")
    if type(top_k) is not int or not 1 <= top_k <= 20:
        raise ValueError("top_k must be an integer between 1 and 20")
    tokens = re.findall(r"\b\w+\b", text.casefold())
    counts = Counter(tokens)
    return {
        "characters": len(text),
        "words": len(tokens),
        "unique_words": len(counts),
        "top_words": [
            {"word": word, "count": count}
            for word, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:top_k]
        ],
    }
