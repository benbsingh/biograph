# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# See license.txt


from frappe.model.meta import get_meta
from frappe.tests import IntegrationTestCase


class TestPatientMessageLog(IntegrationTestCase):
	def test_channel_and_status_options(self):
		meta = get_meta("Patient Message Log")
		self.assertEqual(meta.get_field("channel").options.split("\n"), ["WhatsApp", "SMS"])
		self.assertEqual(
			meta.get_field("status").options.split("\n"), ["Queued", "Sent", "Failed", "Skipped"]
		)
		self.assertTrue(meta.get_field("channel").reqd)
		self.assertTrue(meta.get_field("status").reqd)
