from dataclasses import dataclass


class WhatsAppNotConfigured(Exception):
	"""Raised when WhatsApp Settings lack the values needed to send."""


@dataclass
class SendResult:
	ok: bool
	message_id: str | None = None
	error: str | None = None
	# True when the request may have reached Meta (a read timeout), so the
	# message could have been accepted. Such a send must not be retried over SMS.
	unknown: bool = False
