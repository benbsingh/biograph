from abc import ABC, abstractmethod
from dataclasses import dataclass


class WhatsAppNotConfigured(Exception):
	"""Raised when WhatsApp Settings lack the values needed to send."""


@dataclass
class SendResult:
	ok: bool
	message_id: str | None = None
	error: str | None = None


class WhatsAppProvider(ABC):
	@abstractmethod
	def send_template(self, to, template_name, language_code, body_text) -> SendResult:
		"""Send an approved template message with body_text as its single variable.

		to is an E.164 number. The method returns a SendResult and never raises
		for an API or network failure.
		"""
