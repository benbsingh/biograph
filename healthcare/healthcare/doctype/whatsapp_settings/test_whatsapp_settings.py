# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# See license.txt


from frappe.model.meta import get_meta
from frappe.tests import IntegrationTestCase


class TestWhatsAppSettings(IntegrationTestCase):
	def test_access_token_is_password_field(self):
		self.assertEqual(get_meta("WhatsApp Settings").get_field("access_token").fieldtype, "Password")

	def test_defaults(self):
		meta = get_meta("WhatsApp Settings")
		self.assertEqual(meta.get_field("enabled").default, "0")
		self.assertEqual(meta.get_field("fallback_to_sms").default, "1")
		self.assertEqual(meta.get_field("api_version").default, "v21.0")
		self.assertEqual(meta.get_field("language_code").default, "en")

	def test_only_system_manager_has_permission(self):
		roles = {p.role for p in get_meta("WhatsApp Settings").permissions}
		self.assertEqual(roles, {"System Manager"})
