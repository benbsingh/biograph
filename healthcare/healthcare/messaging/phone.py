import re

import phonenumbers

_E164_RE = re.compile(r"^\+[1-9]\d{7,14}$")
_SEPARATORS_RE = re.compile(r"[\s\-().]")


def to_e164(raw, default_country_code=None):
	"""Return the E.164 form of a phone number (for example +919876543210), or None.

	Spaces, dashes, brackets and dots are ignored. A leading 00 is read as +.
	A number with a leading trunk 0 is national: the 0 is dropped and the
	default_country_code is added. A number without a + or a trunk 0 is read as
	already international only when it starts with default_country_code and is a
	valid number with it. Otherwise default_country_code is added. Without a
	country code, a number without a + is rejected.
	"""
	if not raw:
		return None

	number = _SEPARATORS_RE.sub("", str(raw).strip())
	if number.startswith("00"):
		number = "+" + number[2:]

	if number.startswith("+"):
		return number if _E164_RE.match(number) else None

	country_code = re.sub(r"\D", "", default_country_code or "")
	if not country_code or not number.isdigit():
		return None

	if not number.startswith("0"):
		if number.startswith(country_code):
			if _is_valid_international(number, country_code):
				return "+" + number
			# Starts with the country digits but is not a valid international number.
			# Prefix it only when it is a valid national number; otherwise reject it
			# rather than produce a number that belongs to someone else.
			if not _is_valid_national(number, country_code):
				return None
	candidate = "+" + country_code + number.lstrip("0")
	return candidate if _E164_RE.match(candidate) else None


def _is_valid_international(digits, country_code):
	"""True when digits, read with a + in front, is a valid number for country_code."""
	if not digits.startswith(country_code):
		return False
	try:
		parsed = phonenumbers.parse("+" + digits)
	except phonenumbers.NumberParseException:
		return False
	return phonenumbers.is_valid_number(parsed) and _E164_RE.match("+" + digits) is not None


def _is_valid_national(digits, country_code):
	"""True when digits is a valid national number in any region of country_code."""
	try:
		regions = phonenumbers.region_codes_for_country_code(int(country_code))
	except ValueError:
		return False
	for region in regions:
		try:
			parsed = phonenumbers.parse(digits, region)
		except phonenumbers.NumberParseException:
			continue
		if phonenumbers.is_valid_number(parsed):
			return True
	return False
