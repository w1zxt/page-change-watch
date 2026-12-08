import tempfile
import unittest
from pathlib import Path

from pagewatch import StateStore, allowed_url, content_hash


class PageWatchTests(unittest.TestCase):
    def test_allowlist_requires_exact_host(self):
        self.assertTrue(allowed_url("https://example.com/news", ["example.com"]))
        self.assertFalse(allowed_url("https://other.example.com/", ["example.com"]))
        self.assertFalse(allowed_url("file:///etc/passwd", ["example.com"]))

    def test_content_hash_is_stable(self):
        self.assertEqual(content_hash(b"hello"), content_hash(b"hello"))
        self.assertNotEqual(content_hash(b"hello"), content_hash(b"world"))

    def test_state_transitions(self):
        with tempfile.TemporaryDirectory() as directory:
            store = StateStore(str(Path(directory) / "state.db"))
            self.assertEqual(store.record("https://example.com", "a"), "baseline")
            self.assertEqual(store.record("https://example.com", "a"), "unchanged")
            self.assertEqual(store.record("https://example.com", "b"), "changed")


if __name__ == "__main__":
    unittest.main()
