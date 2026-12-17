import frappe

from healthcare.healthcare.doctype.observation.observation import set_result_flag


def execute():
	"""Set result_flag on draft lab Observations saved before the flag existed.

	Submitted records keep the flag they have, so they are not touched.
	"""
	names = frappe.get_all(
		"Observation",
		filters={"observation_category": "Laboratory", "docstatus": 0, "has_component": 0},
		pluck="name",
	)
	for name in names:
		observation = frappe.get_doc("Observation", name)
		set_result_flag(observation)
		frappe.db.set_value(
			"Observation", name, "result_flag", observation.result_flag, update_modified=False
		)
