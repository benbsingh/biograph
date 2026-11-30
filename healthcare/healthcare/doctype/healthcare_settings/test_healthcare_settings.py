# Copyright (c) 2017, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import unittest
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase

from healthcare.healthcare.doctype.healthcare_settings import healthcare_settings as module

MODULE = "healthcare.healthcare.doctype.healthcare_settings.healthcare_settings"
SENT = {"enabled": True, "channel": "WhatsApp", "status": "Sent"}


class TestHealthcareSettings(IntegrationTestCase):
	pass


class TestSendLabTestMessage(unittest.TestCase):
	def _send(self, alert="lab_emailed", result=SENT):
		db = MagicMock()
		with (
			patch(f"{MODULE}.check_sms_permission") as check,
			patch(f"{MODULE}.send_patient_message", return_value=result) as send,
			patch("frappe.db", db),
		):
			returned = module.send_lab_test_message("LT-1", "9876543210", "Ready", alert)
		return check, send, db.set_value, returned

	def test_routes_through_dispatcher_and_sets_sms_sent_when_sent(self):
		check, send, set_value, returned = self._send()

		check.assert_called_once()
		send.assert_called_once_with("9876543210", "Ready", "lab_emailed", "Lab Test", "LT-1")
		set_value.assert_called_once_with("Lab Test", "LT-1", "sms_sent", 1)
		self.assertEqual(returned, SENT)

	def test_disabled_does_not_touch_sms_sent(self):
		_, _, set_value, _ = self._send(
			alert="lab_printed", result={"enabled": False, "channel": "SMS", "status": "Sent"}
		)

		set_value.assert_not_called()

	def test_failed_send_does_not_set_sms_sent(self):
		_, _, set_value, _ = self._send(result={"enabled": True, "channel": "WhatsApp", "status": "Failed"})

		set_value.assert_not_called()

	def test_permission_is_checked_before_sending(self):
		with (
			patch(f"{MODULE}.check_sms_permission", side_effect=frappe.PermissionError("no")) as check,
			patch(f"{MODULE}.send_patient_message") as send,
		):
			with self.assertRaises(frappe.PermissionError):
				module.send_lab_test_message("LT-1", "9876543210", "Ready", "lab_emailed")

		check.assert_called_once()
		send.assert_not_called()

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
