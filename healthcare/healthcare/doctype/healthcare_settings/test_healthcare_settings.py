# Copyright (c) 2017, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import unittest
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from healthcare.healthcare.doctype.healthcare_settings import healthcare_settings as module

MODULE = "healthcare.healthcare.doctype.healthcare_settings.healthcare_settings"


class TestHealthcareSettings(IntegrationTestCase):
	pass


class TestSendLabTestMessage(unittest.TestCase):
	def _call(self, alert="lab_emailed", result=None, permission_error=None):
		result = result or {"enabled": True, "channel": "WhatsApp", "status": "Sent"}
		with (
			patch(f"{MODULE}.check_sms_permission", side_effect=permission_error) as check,
			patch(f"{MODULE}.send_patient_message", return_value=result) as send,
			patch(f"{MODULE}._mark_lab_test_sms_sent") as set_value,
		):
			if permission_error:
				with self.assertRaises(frappe.PermissionError):
					module.send_lab_test_message("LT-1", "9876543210", "Ready", alert)
				return check, send, set_value, None
			returned = module.send_lab_test_message("LT-1", "9876543210", "Ready", alert)
			return check, send, set_value, returned

	def test_routes_through_dispatcher_and_sets_sms_sent_when_enabled(self):
		check, send, set_value, returned = self._call()

		check.assert_called_once()
		send.assert_called_once_with("9876543210", "Ready", "lab_emailed", "Lab Test", "LT-1")
		set_value.assert_called_once_with("LT-1")
		self.assertEqual(returned["channel"], "WhatsApp")

	def test_disabled_does_not_touch_sms_sent(self):
		_, _, set_value, _ = self._call(
			alert="lab_printed", result={"enabled": False, "channel": "SMS", "status": "Sent"}
		)

		set_value.assert_not_called()

	def test_failed_send_does_not_set_sms_sent(self):
		_, _, set_value, _ = self._call(result={"enabled": True, "channel": "WhatsApp", "status": "Failed"})

		set_value.assert_not_called()

	def test_permission_is_checked_before_sending(self):
		check, send, set_value, _ = self._call(permission_error=frappe.PermissionError("no"))

		check.assert_called_once()
		send.assert_not_called()
		set_value.assert_not_called()

	def test_rejects_unknown_alert_type(self):
		with (
			patch(f"{MODULE}.check_sms_permission"),
			patch(f"{MODULE}.send_patient_message") as send,
			patch("frappe.throw", side_effect=frappe.ValidationError("bad alert")) as throw,
		):
			with self.assertRaises(frappe.ValidationError):
				module.send_lab_test_message("LT-1", "9876543210", "Ready", "registration")

		throw.assert_called_once()
		send.assert_not_called()
