# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# See license.txt

import unittest
from unittest.mock import MagicMock, patch

import frappe

from healthcare.healthcare.doctype.patient_appointment import patient_appointment as module

MODULE = "healthcare.healthcare.doctype.patient_appointment.patient_appointment"
DISPATCHER = "healthcare.healthcare.messaging.dispatcher"
MOBILE = "9876543210"


def _single_values(**values):
	def get_single_value(doctype, field):
		return values.get(field)

	return get_single_value


class TestAppointmentAlerts(unittest.TestCase):
	def setUp(self):
		self.appointment = frappe._dict(name="APPT-1", patient="PAT-1", _comments=None)
		self.db = MagicMock()
		self.db.get_value.return_value = MOBILE
		patcher = patch("frappe.db", self.db)
		patcher.start()
		self.addCleanup(patcher.stop)
		patcher = patch("frappe.render_template", side_effect=lambda text, ctx: text)
		patcher.start()
		self.addCleanup(patcher.stop)

	def test_confirmation_is_skipped_when_flag_is_off(self):
		self.db.get_single_value.side_effect = _single_values(send_appointment_confirmation=0)
		with patch(f"{MODULE}.send_message") as send:
			module.send_confirmation_msg(self.appointment)
		send.assert_not_called()

	def test_confirmation_uses_confirmation_alert_when_flag_is_on(self):
		self.db.get_single_value.side_effect = _single_values(
			send_appointment_confirmation=1, appointment_confirmation_msg="Hi"
		)
		with patch(f"{MODULE}.send_message") as send:
			module.send_confirmation_msg(self.appointment)
		send.assert_called_once_with(self.appointment, "Hi", "appointment_confirmation")

	def test_reminder_sends_once_and_marks_reminded(self):
		self.db.get_single_value.side_effect = _single_values(
			send_appointment_reminder=1, remind_before="01:00:00", appointment_reminder_msg="Soon"
		)
		self.db.get_all.return_value = [frappe._dict(name="APPT-1")]
		with (
			patch(f"{MODULE}.frappe.get_doc", return_value=self.appointment),
			patch(f"{MODULE}.send_message") as send,
		):
			module.send_appointment_reminder()

		send.assert_called_once_with(self.appointment, "Soon", "appointment_reminder")
		self.db.set_value.assert_called_once_with("Patient Appointment", "APPT-1", "reminded", 1)

	def test_failing_appointment_does_not_stop_the_others(self):
		self.db.get_single_value.side_effect = _single_values(
			send_appointment_reminder=1, remind_before="01:00:00", appointment_reminder_msg="Soon"
		)
		self.db.get_all.return_value = [
			frappe._dict(name="APPT-1"),
			frappe._dict(name="APPT-2"),
			frappe._dict(name="APPT-3"),
		]
		docs = {name: frappe._dict(name=name) for name in ["APPT-1", "APPT-2", "APPT-3"]}

		def get_doc(doctype, name):
			if name == "APPT-2":
				raise RuntimeError("bad record")
			return docs[name]

		with (
			patch(f"{MODULE}.frappe.get_doc", side_effect=get_doc),
			patch(f"{MODULE}.send_message") as send,
			patch("frappe.log_error") as log_error,
			patch("frappe.get_traceback", return_value="traceback"),
		):
			module.send_appointment_reminder()

		self.assertEqual([c.args[0].name for c in send.call_args_list], ["APPT-1", "APPT-3"])
		self.assertEqual(
			[c.args for c in self.db.set_value.call_args_list],
			[
				("Patient Appointment", "APPT-1", "reminded", 1),
				("Patient Appointment", "APPT-3", "reminded", 1),
			],
		)
		self.assertEqual(self.db.commit.call_count, 2)
		self.db.rollback.assert_called_once()
		log_error.assert_called_once()

	def test_send_message_never_raises_when_dispatcher_fails(self):
		with (
			patch(f"{MODULE}.send_patient_message", side_effect=RuntimeError("boom")),
			patch("frappe.msgprint") as msgprint,
		):
			module.send_message(self.appointment, "Hi", "appointment_confirmation")

		msgprint.assert_called_once()

	def test_send_message_legacy_path_passes_same_args_as_sms(self):
		with (
			patch(f"{DISPATCHER}.frappe.get_single", return_value=frappe._dict(enabled=0)),
			patch(f"{DISPATCHER}.send_sms") as send_sms,
		):
			module.send_message(self.appointment, "Hi", "appointment_reminder")

		send_sms.assert_called_once_with(receiver_list=[MOBILE], msg="Hi")
