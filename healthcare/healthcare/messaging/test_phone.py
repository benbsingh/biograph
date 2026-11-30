import unittest

from healthcare.healthcare.messaging.phone import to_e164


class TestToE164(unittest.TestCase):
	def test_plus_number_is_kept(self):
		self.assertEqual(to_e164("+919876543210"), "+919876543210")

	def test_separators_are_ignored(self):
		self.assertEqual(to_e164(" +91 98765-43210 "), "+919876543210")
		self.assertEqual(to_e164("+1 (415) 555.0100"), "+14155550100")

	def test_double_zero_prefix_becomes_plus(self):
		self.assertEqual(to_e164("00919876543210"), "+919876543210")

	def test_default_country_code_is_used_without_plus(self):
		self.assertEqual(to_e164("09876543210", "91"), "+919876543210")
		self.assertEqual(to_e164("9876543210", "+91"), "+919876543210")

	def test_missing_country_code_is_rejected(self):
		self.assertIsNone(to_e164("9876543210"))
		self.assertIsNone(to_e164("9876543210", ""))

	def test_invalid_numbers_are_rejected(self):
		for raw in ["", None, "abc", "12", "+12", "+0123456789", "+91abc98765", "+1234567890123456"]:
			with self.subTest(raw=raw):
				self.assertIsNone(to_e164(raw, "91"))
