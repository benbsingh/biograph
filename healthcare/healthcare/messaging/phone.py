import re

_E164_RE = re.compile(r"^\+[1-9]\d{7,14}$")
_SEPARATORS_RE = re.compile(r"[\s\-().]")


def to_e164(raw, default_country_code=None):
	"""Return the E.164 form of a phone number (for example +919876543210), or None.

	Spaces, dashes, brackets and dots are ignored. A leading 00 is read as +.
	A number without a + is prefixed with default_country_code, and its leading
	trunk zeros are dropped. Without a country code, such a number is rejected.
	"""
	if not raw:
		return None

	number = _SEPARATORS_RE.sub("", str(raw).strip())
	if number.startswith("00"):
		number = "+" + number[2:]

	if not number.startswith("+"):
		country_code = re.sub(r"\D", "", default_country_code or "")
		if not country_code:
			return None
		number = "+" + country_code + number.lstrip("0")

	return number if _E164_RE.match(number) else None
