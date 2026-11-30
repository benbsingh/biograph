import frappe
from frappe import _
from frappe.core.doctype.sms_settings.sms_settings import send_sms
from frappe.utils import now_datetime

from healthcare.healthcare.messaging.phone import to_e164
from healthcare.healthcare.messaging.providers.base import SendResult, WhatsAppNotConfigured
from healthcare.healthcare.messaging.providers.meta_cloud import MetaCloudProvider

SETTINGS_DOCTYPE = "WhatsApp Settings"
DEFAULT_API_VERSION = "v21.0"


def send_patient_message(number, message, alert, reference_doctype=None, reference_name=None):
	"""Send a rendered patient alert over WhatsApp when enabled, otherwise over SMS.

	When WhatsApp Settings is disabled this is exactly the previous direct send_sms
	call, and its exceptions still propagate to the caller.

	When enabled, the function never raises: failures are logged and, if
	fallback_to_sms is on, the message goes out by SMS.

	Returns a dict with "enabled", "channel" and "status".
	"""
	try:
		settings = frappe.get_single(SETTINGS_DOCTYPE)
	except Exception:
		# Without readable settings, keep the existing SMS behaviour.
		frappe.log_error(title=_("WhatsApp Settings could not be read"), message=frappe.get_traceback())
		settings = None

	if not settings or not settings.enabled:
		send_sms(receiver_list=[number], msg=message)
		return {"enabled": False, "channel": "SMS", "status": "Sent"}

	try:
		return _send_enabled(settings, number, message, alert, reference_doctype, reference_name)
	except Exception:
		frappe.log_error(title=_("WhatsApp alert could not be processed"), message=frappe.get_traceback())
		return {"enabled": True, "channel": None, "status": "Failed"}


def _send_enabled(settings, number, message, alert, reference_doctype, reference_name):
	log = {
		"alert_type": alert,
		"recipient": number,
		"reference_doctype": reference_doctype,
		"reference_name": reference_name,
	}

	to = to_e164(number, settings.default_country_code)
	if not to:
		_log_message(channel="WhatsApp", status="Skipped", error="Mobile number is not valid E.164", **log)
		frappe.msgprint(_("{0} has no valid mobile number for WhatsApp").format(number), alert=True)
		return {"enabled": True, "channel": None, "status": "Skipped"}

	result = _send_whatsapp_template(settings, to, message, alert)
	if result.ok:
		_log_message(channel="WhatsApp", status="Sent", provider_message_id=result.message_id, **log)
		return {"enabled": True, "channel": "WhatsApp", "status": "Sent"}

	if result.unknown:
		# Meta may already have accepted the message, so an SMS would risk a duplicate.
		_log_message(channel="WhatsApp", status="Unknown", error=result.error, **log)
		frappe.log_error(title=_("WhatsApp alert outcome unknown"), message=result.error)
		return {"enabled": True, "channel": "WhatsApp", "status": "Unknown"}

	_log_message(channel="WhatsApp", status="Failed", error=result.error, **log)
	frappe.log_error(title=_("WhatsApp alert failed"), message=result.error)

	if not settings.fallback_to_sms:
		return {"enabled": True, "channel": "WhatsApp", "status": "Failed"}

	try:
		send_sms(receiver_list=[number], msg=message)
	except Exception:
		frappe.log_error(title=_("SMS fallback failed"), message=frappe.get_traceback())
		_log_message(channel="SMS", status="Failed", error="SMS fallback failed", **log)
		return {"enabled": True, "channel": "SMS", "status": "Failed"}

	_log_message(channel="SMS", status="Sent", **log)
	return {"enabled": True, "channel": "SMS", "status": "Sent"}


def _send_whatsapp_template(settings, to, message, alert):
	try:
		template = settings.get(f"tpl_{alert}")
		if not template:
			raise WhatsAppNotConfigured(f"No WhatsApp template is set for {alert}")
		provider = _get_provider(settings)
		return provider.send_template(to, template, settings.language_code or "en", message)
	except WhatsAppNotConfigured as exc:
		return SendResult(ok=False, error=str(exc))
	except Exception as exc:
		# Only the exception type is kept, so no detail can carry the access token.
		return SendResult(ok=False, error=f"WhatsApp send failed: {type(exc).__name__}")


def _get_provider(settings):
	access_token = settings.get_password("access_token", raise_exception=False)
	if not (settings.phone_number_id and access_token):
		raise WhatsAppNotConfigured("WhatsApp Settings needs a Phone Number ID and an Access Token")
	return MetaCloudProvider(
		settings.phone_number_id, access_token, settings.api_version or DEFAULT_API_VERSION
	)


def _log_message(
	channel,
	status,
	alert_type=None,
	recipient=None,
	reference_doctype=None,
	reference_name=None,
	provider_message_id=None,
	error=None,
):
	try:
		frappe.get_doc(
			{
				"doctype": "Patient Message Log",
				"channel": channel,
				"status": status,
				"alert_type": alert_type,
				"recipient": recipient,
				"reference_doctype": reference_doctype,
				"reference_name": reference_name,
				"provider_message_id": provider_message_id,
				"error": error,
				"sent_at": now_datetime() if status == "Sent" else None,
			}
		).insert(ignore_permissions=True)
	except Exception:
		frappe.log_error(title=_("Patient Message Log could not be saved"), message=frappe.get_traceback())
