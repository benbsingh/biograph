# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# See license.txt

import unittest
from unittest.mock import MagicMock, patch

import frappe

from healthcare.healthcare.doctype.healthcare_settings import healthcare_settings as module

DISPATCHER = "healthcare.healthcare.messaging.dispatcher"
MOBILE = "9876543210"


class TestRegistrationAlert(unittest.TestCase):
	def setUp(self):
		self.db = MagicMock()
		self.db.get_single_value.side_effect = lambda doctype, field: {
			"send_registration_msg": 1,
			"registration_msg": "Welcome {{ doc.patient_name }}",
		}.get(field)
		patcher = patch("frappe.db", self.db)
		patcher.start()
		self.addCleanup(patcher.stop)
		self.doc = frappe._dict(name="PAT-1", mobile=MOBILE, _comments=None, patient_name="Ben")

	def test_registration_routes_through_dispatcher_with_registration_alert(self):
		with (
			patch(f"{module.__name__}.send_patient_message") as send,
			patch("frappe.render_template", return_value="Welcome Ben"),
		):
			module.send_registration_sms(self.doc)

		send.assert_called_once_with(MOBILE, "Welcome Ben", "registration", "Patient", "PAT-1")

	def test_disabled_whatsapp_sends_same_text_over_sms(self):
		with (
			patch(f"{DISPATCHER}.frappe.get_single", return_value=frappe._dict(enabled=0)),
			patch(f"{DISPATCHER}.send_sms") as send_sms,
			patch("frappe.render_template", return_value="Welcome Ben"),
		):
			module.send_registration_sms(self.doc)

		send_sms.assert_called_once_with(receiver_list=[MOBILE], msg="Welcome Ben")

	def test_whatsapp_body_is_the_same_text_as_sms(self):
		settings = frappe._dict(
			enabled=1,
			phone_number_id="1",
			api_version="v21.0",
			default_country_code="91",
			language_code="en",
			fallback_to_sms=0,
			tpl_registration="reg_tpl",
			get_password=lambda *a, **k: "token",
		)
		provider = MagicMock()
		provider.send_template.return_value = frappe._dict(ok=True, message_id="w1", error=None)
		with (
			patch(f"{DISPATCHER}.frappe.get_single", return_value=settings),
			patch(f"{DISPATCHER}.MetaCloudProvider", return_value=provider),
			patch(f"{DISPATCHER}._log_message"),
			patch("frappe.render_template", return_value="Welcome Ben"),
		):
			module.send_registration_sms(self.doc)

		provider.send_template.assert_called_once_with("+919876543210", "reg_tpl", "en", "Welcome Ben")
