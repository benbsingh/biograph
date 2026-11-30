from dataclasses import dataclass


class WhatsAppNotConfigured(Exception):
	"""Raised when WhatsApp Settings lack the values needed to send."""


@dataclass
class SendResult:
	ok: bool
	message_id: str | None = None
	error: str | None = None
