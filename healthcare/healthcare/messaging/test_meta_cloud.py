import unittest
from unittest.mock import MagicMock, patch

import requests

from healthcare.healthcare.messaging.providers.meta_cloud import MetaCloudProvider

TOKEN = "EAAB-secret-token"


def _response(status, body):
	response = MagicMock(status_code=status)
	response.json.return_value = body
	return response


class TestMetaCloudProvider(unittest.TestCase):
	def setUp(self):
		self.provider = MetaCloudProvider("12345", TOKEN, "v21.0")

	@patch("healthcare.healthcare.messaging.providers.meta_cloud.requests.post")
	def test_success_returns_message_id_and_builds_template_payload(self, post):
		post.return_value = _response(200, {"messages": [{"id": "wamid.ABC"}]})

		result = self.provider.send_template("+919876543210", "appt_reminder", "en", "Hello\n  Ben")

		self.assertTrue(result.ok)
		self.assertEqual(result.message_id, "wamid.ABC")
		args, kwargs = post.call_args
		self.assertEqual(args[0], "https://graph.facebook.com/v21.0/12345/messages")
		self.assertEqual(kwargs["headers"], {"Authorization": f"Bearer {TOKEN}"})
		self.assertEqual(kwargs["timeout"], 5)
		payload = kwargs["json"]
		self.assertEqual(payload["to"], "919876543210")
		self.assertEqual(payload["template"]["name"], "appt_reminder")
		self.assertEqual(payload["template"]["language"], {"code": "en"})
		self.assertEqual(
			payload["template"]["components"][0]["parameters"],
			[{"type": "text", "text": "Hello Ben"}],
		)

	@patch("healthcare.healthcare.messaging.providers.meta_cloud.requests.post")
	def test_2xx_without_message_id_is_accepted_with_empty_id(self, post):
		# Meta accepted the message (2xx); a missing id must not become a failure,
		# or the dispatcher would send the same message again by SMS.
		post.return_value = _response(200, {})

		result = self.provider.send_template("+919876543210", "t", "en", "x")

		self.assertTrue(result.ok)
		self.assertFalse(result.unknown)
		self.assertEqual(result.message_id, "")

	@patch("healthcare.healthcare.messaging.providers.meta_cloud.requests.post")
	def test_api_error_returns_failed_result_without_token(self, post):
		post.return_value = _response(400, {"error": {"message": "Template not approved"}})

		result = self.provider.send_template("+919876543210", "t", "en", "x")

		self.assertFalse(result.ok)
		self.assertIn("Template not approved", result.error)
		self.assertNotIn(TOKEN, result.error)

	@patch("healthcare.healthcare.messaging.providers.meta_cloud.requests.post")
	def test_read_timeout_is_unknown_outcome_without_token(self, post):
		post.side_effect = requests.ReadTimeout(f"timed out reading with {TOKEN}")

		result = self.provider.send_template("+919876543210", "t", "en", "x")

		self.assertFalse(result.ok)
		self.assertTrue(result.unknown)
		self.assertEqual(result.error, "WhatsApp request outcome unknown: ReadTimeout")
		self.assertNotIn(TOKEN, result.error)

	@patch("healthcare.healthcare.messaging.providers.meta_cloud.requests.post")
	def test_connection_error_is_definitive_failure_without_token(self, post):
		post.side_effect = requests.ConnectionError(f"refused with {TOKEN}")

		result = self.provider.send_template("+919876543210", "t", "en", "x")

		self.assertFalse(result.ok)
		self.assertFalse(result.unknown)
		self.assertEqual(result.error, "WhatsApp request failed: ConnectionError")
		self.assertNotIn(TOKEN, result.error)

	@patch("healthcare.healthcare.messaging.providers.meta_cloud.requests.post")
	def test_connect_timeout_is_definitive_failure(self, post):
		post.side_effect = requests.ConnectTimeout("connect timed out")

		result = self.provider.send_template("+919876543210", "t", "en", "x")

		self.assertFalse(result.ok)
		self.assertFalse(result.unknown)
