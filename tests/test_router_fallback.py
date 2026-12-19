"""Regression tests for provider outages. No API keys or network needed."""
import unittest
from unittest.mock import Mock, patch

from agents import llm_router as router


class RouterTests(unittest.TestCase):
    def setUp(self):
        keys = patch.object(router, "_get_keys", return_value=(None, None))
        keys.start()
        self.addCleanup(keys.stop)
        post = patch.object(router.requests, "post")
        self.post = post.start()
        self.addCleanup(post.stop)

    def test_both_unavailable_fall_back_once(self):
        self.post.return_value.status_code = 503
        with patch.object(router, "offline_brief", return_value="offline") as offline:
            result = router.generate_resilient_brief("prompt", "XYZ", {}, {}, {})
        self.assertEqual(result, "offline")
        offline.assert_called_once_with("XYZ", {}, {}, {})
        self.assertEqual(
            [call.args[0] for call in self.post.call_args_list],
            [router.HF_MODEL_URL, router.HF_BACKUP_URL],
        )

    def test_backup_success(self):
        answer = "valid answer " * 10
        backup = Mock(status_code=200)
        backup.json.return_value = [{"generated_text": answer.strip()}]
        self.post.side_effect = [Mock(status_code=503), backup]
        self.assertEqual(router.call_huggingface("prompt"), (answer.strip(), "HuggingFace"))
        self.assertEqual(self.post.call_count, 2)

    def test_non_retryable_error_stops_immediately(self):
        self.post.return_value.status_code = 401
        self.assertEqual(router.call_huggingface("prompt"), (None, "HF 401"))
        self.post.assert_called_once()
