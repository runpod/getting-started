import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples/queue-worker"))
from application import analyze
from handler import handler
from streaming_handler import handler as stream_handler


class WorkerTests(unittest.TestCase):
    def test_counts_are_case_insensitive_and_ties_are_stable(self):
        result = handler(
            {"id": "local", "input": {"text": "Build on Runpod. Build something useful."}}
        )
        self.assertEqual(
            result,
            {
                "characters": 40,
                "words": 6,
                "unique_words": 5,
                "top_words": [
                    {"word": "build", "count": 2},
                    {"word": "on", "count": 1},
                    {"word": "runpod", "count": 1},
                ],
            },
        )

    def test_unicode_and_punctuation(self):
        self.assertEqual(analyze("Café café GPU", 1)["top_words"], [{"word": "café", "count": 2}])
        self.assertEqual(analyze("...!")["words"], 0)

    def test_invalid_input_and_recovery(self):
        for data in [
            None,
            [],
            {},
            {"text": " "},
            {"text": 5},
            {"text": "ok", "top_k": True},
            {"text": "ok", "top_k": 0},
            {"text": "ok", "top_k": 21},
            {"text": "a" * 100_001},
        ]:
            with self.subTest(data_type=type(data).__name__), self.assertRaises(ValueError):
                handler({"id": "invalid", "input": data})
        self.assertEqual(handler({"id": "valid", "input": {"text": "ok"}})["words"], 1)

    def test_stream_matches_ranked_result(self):
        data = {"text": "ship build ship test build ship", "top_k": 3}
        chunks = list(stream_handler({"id": "stream", "input": data}))
        self.assertEqual(
            chunks,
            [
                {"index": 0, "word": "ship", "count": 3},
                {"index": 1, "word": "build", "count": 2},
                {"index": 2, "word": "test", "count": 1},
            ],
        )


if __name__ == "__main__":
    unittest.main()
