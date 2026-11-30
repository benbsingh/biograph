import unittest
from unittest.mock import MagicMock, patch

from healthcare.healthcare.messaging.dispatcher import send_patient_message
from healthcare.healthcare.messaging.providers.base import SendResult

DISPATCHER = "healthcare.healthcare.messaging.dispatcher"
TOKEN = "EAAB-secret-token"


class FakeSettings:
	def __init__(self, **overrides):
		self.enabled = 1
		self.phone_number_id = "12345"
		self.access_token = TOKEN
		self.api_version = "v21.0"
		self.default_country_code = "91"
		self.language_code = "en"
		self.fallback_to_sms = 1
		self.tpl_registration = "registration_tpl"
		self.tpl_appointment_confirmation = "confirm_tpl"
		self.tpl_appointment_reminder = "reminder_tpl"
		self.tpl_lab_emailed = "lab_emailed_tpl"
		self.tpl_lab_printed = "lab_printed_tpl"
		for key, value in overrides.items():
			setattr(self, key, value)

	def get(self, key, default=None):
		return getattr(self, key, default)

	def get_password(self, fieldname, raise_exception=True):
		return getattr(self, fieldname) or None


class TestSendPatientMessage(unittest.TestCase):
	def setUp(self):
		self.logged = []
		patches = [
			patch(f"{DISPATCHER}._log_message", side_effect=lambda **kw: self.logged.append(kw)),
			patch(f"{DISPATCHER}.send_sms"),
			patch("frappe.msgprint"),
			patch("frappe.log_error"),
		]
		self.log_message, self.send_sms, self.msgprint, self.log_error = [p.start() for p in patches]
		for p in patches:
			self.addCleanup(p.stop)

	def _use_settings(self, settings):
		patcher = patch(f"{DISPATCHER}.frappe.get_single", return_value=settings)
		patcher.start()
		self.addCleanup(patcher.stop)

	def _use_provider(self, result):
		provider = MagicMock()
		provider.send_template.return_value = result
		cls = patch(f"{DISPATCHER}.MetaCloudProvider", return_value=provider)
		cls.start()
		self.addCleanup(cls.stop)
		return provider

	def test_disabled_calls_send_sms_exactly_as_before(self):
		self._use_settings(FakeSettings(enabled=0))

		result = send_patient_message("9876543210", "Hello", "registration", "Patient", "PAT-1")

		self.send_sms.assert_called_once_with(receiver_list=["9876543210"], msg="Hello")
		self.assertEqual(result["channel"], "SMS")
		self.assertEqual(self.logged, [])

	def test_disabled_send_sms_errors_still_propagate(self):
		self._use_settings(FakeSettings(enabled=0))
		self.send_sms.side_effect = RuntimeError("gateway down")

		with self.assertRaises(RuntimeError):
			send_patient_message("9876543210", "Hello", "registration")

	def test_enabled_sends_template_and_not_sms(self):
		self._use_settings(FakeSettings())
		provider = self._use_provider(SendResult(ok=True, message_id="wamid.1"))

		result = send_patient_message("09876543210", "Hello", "registration", "Patient", "PAT-1")

		provider.send_template.assert_called_once_with("+919876543210", "registration_tpl", "en", "Hello")
		self.send_sms.assert_not_called()
		self.assertEqual(result, {"enabled": True, "channel": "WhatsApp", "status": "Sent"})
		self.assertEqual(self.logged[-1]["channel"], "WhatsApp")
		self.assertEqual(self.logged[-1]["status"], "Sent")
		self.assertEqual(self.logged[-1]["provider_message_id"], "wamid.1")
		self.assertEqual(self.logged[-1]["recipient"], "09876543210")
		self.assertEqual(self.logged[-1]["reference_name"], "PAT-1")

	def test_accepted_without_message_id_does_not_fall_back_to_sms(self):
		self._use_settings(FakeSettings(fallback_to_sms=1))
		self._use_provider(SendResult(ok=True, message_id=""))

		result = send_patient_message("9876543210", "Hello", "registration", "Patient", "PAT-1")

		self.send_sms.assert_not_called()
		self.assertEqual(result, {"enabled": True, "channel": "WhatsApp", "status": "Sent"})
		self.assertEqual(self.logged[-1]["status"], "Sent")
		self.assertEqual(self.logged[-1]["provider_message_id"], "")

	def test_api_error_with_fallback_sends_sms_and_logs_failure(self):
		self._use_settings(FakeSettings(fallback_to_sms=1))
		self._use_provider(SendResult(ok=False, error="WhatsApp API error 400: Template not approved"))

		result = send_patient_message("9876543210", "Hello", "registration")

		self.send_sms.assert_called_once_with(receiver_list=["9876543210"], msg="Hello")
		self.assertEqual(result["channel"], "SMS")
		self.assertEqual(
			[(r["channel"], r["status"]) for r in self.logged], [("WhatsApp", "Failed"), ("SMS", "Sent")]
		)
		self.assertIn("Template not approved", self.logged[0]["error"])
		self.log_error.assert_called()

	def test_api_error_without_fallback_sends_no_sms(self):
		self._use_settings(FakeSettings(fallback_to_sms=0))
		self._use_provider(SendResult(ok=False, error="WhatsApp API error 500: no detail"))

		result = send_patient_message("9876543210", "Hello", "registration")

		self.send_sms.assert_not_called()
		self.assertEqual(result["status"], "Failed")
		self.assertEqual([(r["channel"], r["status"]) for r in self.logged], [("WhatsApp", "Failed")])

	def test_read_timeout_is_unknown_and_never_sends_sms(self):
		self._use_settings(FakeSettings(fallback_to_sms=1))
		self._use_provider(
			SendResult(ok=False, unknown=True, error="WhatsApp request outcome unknown: ReadTimeout")
		)

		result = send_patient_message("9876543210", "Hello", "registration", "Patient", "PAT-1")

		self.send_sms.assert_not_called()
		self.assertEqual(result, {"enabled": True, "channel": "WhatsApp", "status": "Unknown"})
		self.assertEqual([(r["channel"], r["status"]) for r in self.logged], [("WhatsApp", "Unknown")])
		self.assertEqual(self.logged[0]["reference_name"], "PAT-1")

	def test_connection_failure_falls_back_to_sms(self):
		self._use_settings(FakeSettings(fallback_to_sms=1))
		self._use_provider(SendResult(ok=False, error="WhatsApp request failed: ConnectionError"))

		result = send_patient_message("9876543210", "Hello", "registration")

		self.send_sms.assert_called_once_with(receiver_list=["9876543210"], msg="Hello")
		self.assertEqual(result["channel"], "SMS")

	def test_missing_token_falls_back_to_sms(self):
		self._use_settings(FakeSettings(access_token="", fallback_to_sms=1))
		provider_cls = patch(f"{DISPATCHER}.MetaCloudProvider")
		mock_cls = provider_cls.start()
		self.addCleanup(provider_cls.stop)

		result = send_patient_message("9876543210", "Hello", "registration")

		mock_cls.assert_not_called()
		self.send_sms.assert_called_once_with(receiver_list=["9876543210"], msg="Hello")
		self.assertEqual(result["channel"], "SMS")

	def test_missing_template_falls_back_to_sms(self):
		self._use_settings(FakeSettings(tpl_registration="", fallback_to_sms=1))
		self._use_provider(SendResult(ok=True, message_id="unused"))

		send_patient_message("9876543210", "Hello", "registration")

		self.send_sms.assert_called_once()

	def test_provider_exception_never_raises_and_does_not_leak_token(self):
		self._use_settings(FakeSettings(fallback_to_sms=0))
		provider = MagicMock()
		provider.send_template.side_effect = RuntimeError(f"boom {TOKEN}")
		patch(f"{DISPATCHER}.MetaCloudProvider", return_value=provider).start()
		self.addCleanup(patch.stopall)

		result = send_patient_message("9876543210", "Hello", "registration")

		self.assertEqual(result["status"], "Failed")
		self.assertNotIn(TOKEN, str(self.logged))
		self.assertEqual(self.logged[0]["error"], "WhatsApp send failed: RuntimeError")

	def test_invalid_number_is_skipped_with_log_and_message(self):
		self._use_settings(FakeSettings())
		provider = self._use_provider(SendResult(ok=True, message_id="unused"))

		result = send_patient_message("abc", "Hello", "registration", "Patient", "PAT-1")

		provider.send_template.assert_not_called()
		self.send_sms.assert_not_called()
		self.assertEqual(result["status"], "Skipped")
		self.assertEqual(self.logged[-1]["status"], "Skipped")
		self.msgprint.assert_called_once()

	def test_settings_read_failure_keeps_sms_behaviour(self):
		with patch(f"{DISPATCHER}.frappe.get_single", side_effect=RuntimeError("db")):
			result = send_patient_message("9876543210", "Hello", "registration")

		self.send_sms.assert_called_once_with(receiver_list=["9876543210"], msg="Hello")
		self.assertEqual(result["channel"], "SMS")
		self.log_error.assert_called()
