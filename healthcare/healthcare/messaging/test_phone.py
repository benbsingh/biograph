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

	def test_local_number_with_trunk_zero_gets_country_code_once(self):
		self.assertEqual(to_e164("09876543210", "+91"), "+919876543210")
		self.assertEqual(to_e164("09876543210", "91"), "+919876543210")

	def test_local_number_without_trunk_zero_gets_country_code_once(self):
		self.assertEqual(to_e164("9876543210", "+91"), "+919876543210")
		self.assertEqual(to_e164("9876543210", "91"), "+919876543210")

	def test_number_already_containing_country_code_is_not_prefixed_again(self):
		self.assertEqual(to_e164("919876543210", "+91"), "+919876543210")
		self.assertEqual(to_e164("919876543210", "91"), "+919876543210")

	def test_invalid_number_already_containing_country_code_is_rejected(self):
		# 910000000000 starts with 91 but is not a valid number with or without it.
		# It must not be prefixed again into +91910000000000.
		self.assertIsNone(to_e164("910000000000", "+91"))
		self.assertIsNone(to_e164("910000000000", "91"))
		self.assertIsNone(to_e164("9100000000000", "+91"))

	def test_trunk_zero_then_country_code_is_not_prefixed_again(self):
		# 0 + 919876543210: the trunk 0 is dropped, and the rest is already a valid
		# international number, so it must not become +91919876543210.
		self.assertEqual(to_e164("0919876543210", "+91"), "+919876543210")

	def test_trunk_zero_then_invalid_country_code_prefix_is_rejected(self):
		# 0 + 910000000000 is neither a valid international nor a valid national number.
		self.assertIsNone(to_e164("0910000000000", "+91"))

	def test_trunk_zero_local_number_gets_country_code_once(self):
		self.assertEqual(to_e164("09876543210", "+91"), "+919876543210")

	def test_local_number_that_starts_with_country_digits_is_still_prefixed(self):
		# 9112345678 is not a valid Indian number with 91 in front, so it is local.
		self.assertEqual(to_e164("9112345678", "+91"), "+919112345678")

	def test_plain_e164_number_is_kept_regardless_of_default_country(self):
		self.assertEqual(to_e164("+919876543210", "+1"), "+919876543210")
		self.assertEqual(to_e164("+919876543210", None), "+919876543210")

	def test_missing_country_code_is_rejected(self):
		self.assertIsNone(to_e164("9876543210"))
		self.assertIsNone(to_e164("9876543210", ""))

	def test_invalid_numbers_are_rejected(self):
		for raw in ["", None, "abc", "12", "+12", "+0123456789", "+91abc98765", "+1234567890123456"]:
			with self.subTest(raw=raw):
				self.assertIsNone(to_e164(raw, "91"))
