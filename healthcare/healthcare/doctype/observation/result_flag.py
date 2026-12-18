"""Abnormal or critical flag for lab Observation results (BR-1.6).

Pure logic: no database calls. The controller passes in the Observation and its
Observation Template and stores the returned flag.
"""

import math

FLAG_NORMAL = "Normal"
FLAG_ABNORMAL = "Abnormal"
FLAG_CRITICAL = "Critical"
NUMERIC_TYPES = ("Quantity", "Numeric", "Range")
SELECT_TYPES = ("Select", "Boolean")


def get_matching_reference_ranges(doc, template_doc):
	"""Return the template reference rows that apply to this result, in idx order.

	Filters by gender (applies_to) and by age. A Range row applies only when the
	patient has an age in days that falls inside its bounds. Other rows apply
	when they are age "All" or when the patient has no age in days.
	"""
	matching = []
	for child in template_doc.observation_reference_range:
		if not child.applies_to == "All":
			if not child.applies_to == doc.gender:
				continue
		if child.age == "Range":
			day_from = day_to = 0
			if child.from_age_type == "Months":
				day_from = float(child.age_from) * 30.436875
			elif child.from_age_type == "Years":
				day_from = float(child.age_from) * 365.2425
			elif child.from_age_type == "Days":
				day_from = float(child.age_from)

			if child.to_age_type == "Months":
				day_to = float(child.age_to) * 30.436875
			elif child.to_age_type == "Years":
				day_to = float(child.age_to) * 365.2425
			elif child.to_age_type == "Days":
				day_to = float(child.age_to)

			if doc.days and float(day_from) <= float(doc.days) <= float(day_to):
				matching.append(child)

		elif child.age == "All" or not doc.days:
			matching.append(child)

	return matching


def get_flag_reference_row(doc, template_doc):
	"""Return the single reference row the flag is computed from, or None.

	Without an age in days, only rows with age "All" qualify, so the flag never
	depends on an age-specific row when the patient's age is unknown.
	"""
	rows = get_matching_reference_ranges(doc, template_doc)
	if not doc.days:
		rows = [row for row in rows if row.age == "All"]
	return rows[0] if rows else None


def _is_bound_set(value):
	"""A bound counts as set when it is not None. A stored 0 is a real zero."""
	return value is not None and value != ""


def _range_set(low, high):
	return _is_bound_set(low) and _is_bound_set(high)


def compute_numeric_flag(value, row):
	"""Return the flag for a numeric result against a reference row.

	The normal range is inclusive. Critical limits are strict. Critical overrides
	Abnormal.
	"""
	try:
		result = float(value)
	except (TypeError, ValueError):
		return ""
	if not math.isfinite(result):
		return ""

	normal_set = _range_set(row.normal_from, row.normal_to)
	critical_set = _range_set(row.critical_from, row.critical_to)
	if not normal_set and not critical_set:
		return ""

	if critical_set and (result < float(row.critical_from) or result > float(row.critical_to)):
		return FLAG_CRITICAL
	if normal_set and (result < float(row.normal_from) or result > float(row.normal_to)):
		return FLAG_ABNORMAL
	if normal_set:
		return FLAG_NORMAL
	return ""


def compute_select_or_boolean_flag(result, data_type, row):
	"""Return the flag for a Select or Boolean result against a reference row."""
	if not result:
		return ""
	if data_type == "Select":
		critical_value, abnormal_value = row.critical_select, row.abnormal_select
	elif data_type == "Boolean":
		critical_value, abnormal_value = row.critical_boolean_value, row.abnormal_boolean_value
	else:
		return ""

	if critical_value and result == critical_value:
		return FLAG_CRITICAL
	if abnormal_value and result == abnormal_value:
		return FLAG_ABNORMAL
	return FLAG_NORMAL


def compute_result_flag(doc, template_doc):
	"""Return the flag for an Observation, or "" when no flag applies.

	No flag applies to non-laboratory observations, component observations, data
	types other than numeric, Select and Boolean, or results with no matching
	reference row.
	"""
	if doc.observation_category != "Laboratory" or doc.has_component:
		return ""

	data_type = doc.permitted_data_type
	if data_type not in NUMERIC_TYPES + SELECT_TYPES:
		return ""

	row = get_flag_reference_row(doc, template_doc)
	if row is None:
		return ""

	if data_type in NUMERIC_TYPES:
		return compute_numeric_flag(doc.result_data, row)
	result = doc.result_select if data_type == "Select" else doc.result_boolean
	return compute_select_or_boolean_flag(result, data_type, row)
