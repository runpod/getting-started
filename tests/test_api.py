import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests
from runpod.cli.groups.config import functions as credential_store

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from runpod_starter import ApiError, RunpodClient, segment, wait_for_job


class ClientTests(unittest.TestCase):
    def test_plans_use_separate_hosts_and_never_include_auth(self):
        client = RunpodClient(api_key="private-test-value")
        plan = client.plan("POST", "/endpoint/run", api="jobs", payload={"input": {"x": 1}})
        self.assertEqual(plan["url"], "https://api.runpod.ai/v2/endpoint/run")
        self.assertEqual(client.plan("GET", "/pods")["url"], "https://api.runpod.io/v2/pods")
        self.assertNotIn("private-test-value", str(plan))

    def test_default_blocks_all_requests_before_transport(self):
        client = RunpodClient(api_key="test")
        with patch.object(client.session, "request") as transport:
            with self.assertRaisesRegex(RuntimeError, "disabled"):
                client.request("GET", "/pods")
            transport.assert_not_called()

    def test_live_reads_do_not_enable_writes_or_jobs(self):
        client = RunpodClient(live=True, api_key="test")
        with patch.object(client.session, "request") as transport:
            for method, path in [
                ("POST", "/endpoint/run"),
                ("DELETE", "/pods/a"),
                ("PATCH", "/serverless/a"),
            ]:
                with (
                    self.subTest(method=method),
                    self.assertRaisesRegex(RuntimeError, "ALLOW_MUTATIONS"),
                ):
                    client.request(method, path)
            transport.assert_not_called()

    def test_missing_credentials_fail_before_transport(self):
        client = RunpodClient(live=True, api_key=" ")
        with patch.object(client.session, "request") as transport:
            with self.assertRaisesRegex(RuntimeError, "rp login"):
                client.request("GET", "/pods")
            transport.assert_not_called()

    def test_live_request_sets_auth_timeout_and_blocks_redirects(self):
        client = RunpodClient(live=True, allow_mutations=True, api_key="test")
        response = Mock(status_code=200, content=b'{"id":"job-a"}')
        response.json.return_value = {"id": "job-a"}
        with patch.object(client.session, "request", return_value=response) as transport:
            result = client.request(
                "POST", "/endpoint/run", api="jobs", payload={"input": {"x": 1}}
            )
        self.assertEqual(result, {"id": "job-a"})
        kwargs = transport.call_args.kwargs
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test")
        self.assertEqual(kwargs["timeout"], 30)
        self.assertFalse(kwargs["allow_redirects"])
        transport.assert_called_once()

    def test_http_failure_omits_private_body_and_204_is_supported(self):
        client = RunpodClient(live=True, api_key="test")
        with patch.object(
            client.session, "request", return_value=Mock(status_code=401, content=b"secret")
        ):
            with self.assertRaises(ApiError) as error:
                client.request("GET", "/pods")
            self.assertEqual(error.exception.status_code, 401)
            self.assertNotIn("secret", str(error.exception))
        with patch.object(
            client.session, "request", return_value=Mock(status_code=204, content=b"")
        ):
            self.assertIsNone(client.request("GET", "/pods"))

    def test_network_failure_does_not_retry_or_repeat_payload(self):
        client = RunpodClient(live=True, allow_mutations=True, api_key="test")
        with patch.object(
            client.session, "request", side_effect=requests.Timeout("private details")
        ) as transport:
            with self.assertRaisesRegex(RuntimeError, "in transit") as error:
                client.request("POST", "/pods", payload={"env": {"SECRET": "private"}})
            self.assertNotIn("private", str(error.exception))
            transport.assert_called_once()

    def test_rejects_external_urls_path_injection_and_invalid_ids(self):
        client = RunpodClient()
        for path in [
            "https://evil.example",
            "//evil.example",
            "/../pods",
            "/pods?key=test",
            "/pods#x",
        ]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                client.plan("GET", path)
        for value in ["", None, "../pod", "pod/job"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                segment(value)
        self.assertEqual(segment("job-123_a"), "job-123_a")


class CredentialTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.config = Path(directory.name) / "config.toml"
        self.store_patch = patch.object(credential_store, "CREDENTIAL_FILE", str(self.config))
        self.store_patch.start()
        self.addCleanup(self.store_patch.stop)
        self.env_patch = patch.dict("os.environ", {"RUNPOD_API_KEY": "", "RUNPOD_PROFILE": ""})
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

    def test_saved_login_is_used_without_environment_key(self):
        self.config.write_text('[default]\napi_key = "saved-test-key"\n', encoding="utf-8")
        self.assertEqual(RunpodClient().api_key, "saved-test-key")

    def test_environment_key_takes_precedence_over_saved_login(self):
        self.config.write_text('[default]\napi_key = "saved-test-key"\n', encoding="utf-8")
        with patch.dict("os.environ", {"RUNPOD_API_KEY": "environment-test-key"}):
            self.assertEqual(RunpodClient().api_key, "environment-test-key")

    def test_explicit_key_takes_precedence_and_can_disable_saved_login(self):
        self.config.write_text('[default]\napi_key = "saved-test-key"\n', encoding="utf-8")
        self.assertEqual(RunpodClient(api_key="explicit-test-key").api_key, "explicit-test-key")
        self.assertEqual(RunpodClient(api_key="").api_key, "")

    def test_selected_profile_is_used(self):
        self.config.write_text(
            '[default]\napi_key = "default-key"\n[work]\napi_key = "work-key"\n',
            encoding="utf-8",
        )
        with patch.dict("os.environ", {"RUNPOD_PROFILE": "work"}):
            self.assertEqual(RunpodClient().api_key, "work-key")

    def test_recreating_client_reads_newly_saved_login(self):
        self.assertEqual(RunpodClient().api_key, "")
        self.config.write_text('[default]\napi_key = "new-login-key"\n', encoding="utf-8")
        self.assertEqual(RunpodClient().api_key, "new-login-key")

    def test_missing_invalid_or_unknown_profile_does_not_break_offline_work(self):
        self.assertEqual(RunpodClient().api_key, "")
        self.config.write_text("invalid TOML [", encoding="utf-8")
        self.assertEqual(RunpodClient().api_key, "")
        self.config.write_text('[other]\napi_key = "other-key"\n', encoding="utf-8")
        self.assertEqual(RunpodClient().api_key, "")


class PollingTests(unittest.TestCase):
    def test_polling_returns_completed_output_without_resubmission(self):
        client = Mock()
        client.request.side_effect = [
            {"status": "IN_QUEUE"},
            {"status": "IN_PROGRESS"},
            {"status": "COMPLETED", "output": {"value": 5}},
        ]
        with patch("runpod_starter.api.time.sleep"):
            result = wait_for_job(client, "endpoint", "job-a", timeout=10)
        self.assertEqual(result["output"], {"value": 5})
        self.assertTrue(
            all(
                call.args == ("GET", "/endpoint/status/job-a")
                for call in client.request.call_args_list
            )
        )

    def test_terminal_failures_and_unknown_states_are_not_success(self):
        for status in ["FAILED", "CANCELLED", "TIMED_OUT", "SURPRISE"]:
            client = Mock()
            client.request.return_value = {"status": status}
            with self.subTest(status=status), self.assertRaises(RuntimeError):
                wait_for_job(client, "endpoint", "job-a")

    def test_deadline_stops_polling_without_cancelling_job(self):
        client = Mock()
        client.request.return_value = {"status": "IN_PROGRESS"}
        with patch("runpod_starter.api.time.monotonic", side_effect=[0, 0, 2, 2]):
            with self.assertRaisesRegex(TimeoutError, "may still be running"):
                wait_for_job(client, "endpoint", "job-a", timeout=1)
        client.request.assert_called_once()
        self.assertEqual(client.request.call_args.kwargs["timeout"], 1)

    def test_invalid_polling_settings(self):
        for timeout, interval in [(0, 1), (1, 0), (-1, 2)]:
            with self.assertRaises(ValueError):
                wait_for_job(Mock(), "endpoint", "job", timeout=timeout, interval=interval)


if __name__ == "__main__":
    unittest.main()
