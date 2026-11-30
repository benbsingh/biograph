import re

import requests

from healthcare.healthcare.messaging.providers.base import SendResult

GRAPH_URL = "https://graph.facebook.com/{api_version}/{phone_number_id}/messages"
TIMEOUT_SECONDS = 5


class MetaCloudProvider:
	"""WhatsApp Cloud API (Meta Graph API) sender."""

	def __init__(self, phone_number_id, access_token, api_version):
		self.phone_number_id = phone_number_id
		self.access_token = access_token
		self.api_version = api_version

	def send_template(self, to, template_name, language_code, body_text):
		url = GRAPH_URL.format(api_version=self.api_version, phone_number_id=self.phone_number_id)
		payload = {
			"messaging_product": "whatsapp",
			"to": to.lstrip("+"),
			"type": "template",
			"template": {
				"name": template_name,
				"language": {"code": language_code},
				"components": [
					{
						"type": "body",
						"parameters": [{"type": "text", "text": _clean_parameter(body_text)}],
					}
				],
			},
		}
		headers = {"Authorization": f"Bearer {self.access_token}"}

		try:
			response = requests.post(url, json=payload, headers=headers, timeout=TIMEOUT_SECONDS)
		except requests.ConnectionError as exc:
			# Connection failures (including connect timeouts) happen before the request is sent.
			return SendResult(ok=False, error=f"WhatsApp request failed: {type(exc).__name__}")
		except requests.RequestException as exc:
			# A read timeout happens after the request was sent, so Meta may have accepted it.
			return SendResult(
				ok=False,
				unknown=True,
				error=f"WhatsApp request outcome unknown: {type(exc).__name__}",
			)

		if response.status_code >= 400:
			return SendResult(ok=False, error=_graph_error(response))

		# A 2xx response means Meta accepted the message. A missing id only loses the
		# reference, so it must not look like a failure (that would send an SMS duplicate).
		try:
			message_id = response.json()["messages"][0]["id"]
		except (ValueError, KeyError, IndexError, TypeError):
			message_id = ""
		return SendResult(ok=True, message_id=message_id)


def _clean_parameter(text):
	"""WhatsApp template text parameters reject newlines, tabs and runs of spaces."""
	return re.sub(r"\s+", " ", text or "").strip()


def _graph_error(response):
	try:
		message = response.json().get("error", {}).get("message")
	except ValueError:
		message = None
	return f"WhatsApp API error {response.status_code}: {message or 'no detail'}"
