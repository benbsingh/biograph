# Copyright (c) 2026, healthcare and Contributors
# See license.txt

import unittest

import frappe

from healthcare.healthcare.doctype.observation.result_flag import (
	compute_numeric_flag,
	compute_result_flag,
	compute_select_or_boolean_flag,
	get_flag_reference_row,
	get_matching_reference_ranges,
)


def ref_row(**kwargs):
	defaults = {
		"applies_to": "All",
		"age": "All",
		"from_age_type": None,
		"age_from": None,
		"to_age_type": None,
		"age_to": None,
		"normal_from": None,
		"normal_to": None,
		"critical_from": None,
		"critical_to": None,
		"normal_select": None,
		"abnormal_select": None,
		"critical_select": None,
		"normal_boolean_value": None,
		"abnormal_boolean_value": None,
		"critical_boolean_value": None,
	}
	defaults.update(kwargs)
	return frappe._dict(defaults)


def template_with(*rows):
	return frappe._dict(observation_reference_range=list(rows))


def observation(**kwargs):
	defaults = {
		"observation_category": "Laboratory",
		"has_component": 0,
		"permitted_data_type": "Quantity",
		"result_data": None,
		"result_select": None,
		"result_boolean": None,
		"gender": None,
		"days": 10000,
	}
	defaults.update(kwargs)
	return frappe._dict(defaults)


GLUCOSE = ref_row(normal_from=70, normal_to=100, critical_from=40, critical_to=400)


class TestRangeSelection(unittest.TestCase):
	def test_gender_mismatch_is_excluded(self):
		row = ref_row(applies_to="Female", normal_from=1, normal_to=2)
		doc = observation(gender="Male")
		self.assertEqual(get_matching_reference_ranges(doc, template_with(row)), [])

	def test_gender_match_is_included(self):
		row = ref_row(applies_to="Female", normal_from=1, normal_to=2)
		doc = observation(gender="Female")
		self.assertEqual(get_matching_reference_ranges(doc, template_with(row)), [row])

	def test_age_range_inside_bounds_is_included(self):
		row = ref_row(age="Range", from_age_type="Years", age_from=18, to_age_type="Years", age_to=65)
		doc = observation(days=30 * 365)
		self.assertEqual(get_matching_reference_ranges(doc, template_with(row)), [row])

	def test_age_range_outside_bounds_is_excluded(self):
		row = ref_row(age="Range", from_age_type="Years", age_from=18, to_age_type="Years", age_to=65)
		doc = observation(days=10 * 365)
		self.assertEqual(get_matching_reference_ranges(doc, template_with(row)), [])

	def test_no_days_excludes_range_rows_and_keeps_all_rows(self):
		range_row = ref_row(age="Range", from_age_type="Years", age_from=0, to_age_type="Years", age_to=99)
		all_row = ref_row(age="All", normal_from=1, normal_to=2)
		doc = observation(days=0)
		self.assertEqual(get_matching_reference_ranges(doc, template_with(range_row, all_row)), [all_row])

	def test_flag_row_without_days_uses_only_all_rows(self):
		range_row = ref_row(age="Range", from_age_type="Years", age_from=0, to_age_type="Years", age_to=99)
		doc = observation(days=None)
		self.assertIsNone(get_flag_reference_row(doc, template_with(range_row)))

	def test_flag_row_without_days_picks_all_row(self):
		all_row = ref_row(age="All", normal_from=1, normal_to=2)
		doc = observation(days=None)
		self.assertIs(get_flag_reference_row(doc, template_with(all_row)), all_row)


class TestNumericFlag(unittest.TestCase):
	def test_value_on_normal_lower_bound_is_normal(self):
		self.assertEqual(compute_numeric_flag("70", GLUCOSE), "Normal")

	def test_value_on_normal_upper_bound_is_normal(self):
		self.assertEqual(compute_numeric_flag("100", GLUCOSE), "Normal")

	def test_value_above_normal_upper_bound_is_abnormal(self):
		self.assertEqual(compute_numeric_flag("100.01", GLUCOSE), "Abnormal")

	def test_value_below_normal_lower_bound_is_abnormal(self):
		self.assertEqual(compute_numeric_flag("69.99", GLUCOSE), "Abnormal")

	def test_value_on_critical_upper_bound_is_abnormal_not_critical(self):
		self.assertEqual(compute_numeric_flag("400", GLUCOSE), "Abnormal")

	def test_value_above_critical_upper_bound_is_critical(self):
		self.assertEqual(compute_numeric_flag("400.01", GLUCOSE), "Critical")

	def test_value_below_critical_lower_bound_is_critical(self):
		self.assertEqual(compute_numeric_flag("39.99", GLUCOSE), "Critical")

	def test_value_on_critical_lower_bound_is_abnormal_not_critical(self):
		self.assertEqual(compute_numeric_flag("40", GLUCOSE), "Abnormal")

	def test_critical_overrides_abnormal(self):
		self.assertEqual(compute_numeric_flag("500", GLUCOSE), "Critical")

	def test_empty_or_non_numeric_result_is_empty(self):
		for value in ("", None, "abc", "<5", "nan", "inf"):
			with self.subTest(value=value):
				self.assertEqual(compute_numeric_flag(value, GLUCOSE), "")

	def test_no_bounds_is_empty(self):
		self.assertEqual(compute_numeric_flag("50", ref_row()), "")

	def test_stored_zero_is_a_real_lower_bound(self):
		row = ref_row(normal_from=0, normal_to=10)
		self.assertEqual(compute_numeric_flag("0", row), "Normal")
		self.assertEqual(compute_numeric_flag("-0.5", row), "Abnormal")

	def test_only_critical_range_set_inside_is_empty(self):
		row = ref_row(critical_from=40, critical_to=400)
		self.assertEqual(compute_numeric_flag("100", row), "")
		self.assertEqual(compute_numeric_flag("500", row), "Critical")


class TestSelectAndBooleanFlag(unittest.TestCase):
	def test_select_critical_wins_over_abnormal_when_equal(self):
		row = ref_row(critical_select="Positive", abnormal_select="Positive")
		self.assertEqual(compute_select_or_boolean_flag("Positive", "Select", row), "Critical")

	def test_select_abnormal_match(self):
		row = ref_row(critical_select="Critical", abnormal_select="Reactive")
		self.assertEqual(compute_select_or_boolean_flag("Reactive", "Select", row), "Abnormal")

	def test_select_other_value_is_normal(self):
		row = ref_row(critical_select="Critical", abnormal_select="Reactive")
		self.assertEqual(compute_select_or_boolean_flag("Non-reactive", "Select", row), "Normal")

	def test_boolean_critical_and_abnormal(self):
		row = ref_row(critical_boolean_value="Yes", abnormal_boolean_value="No")
		self.assertEqual(compute_select_or_boolean_flag("Yes", "Boolean", row), "Critical")
		self.assertEqual(compute_select_or_boolean_flag("No", "Boolean", row), "Abnormal")

	def test_empty_select_result_is_empty(self):
		self.assertEqual(compute_select_or_boolean_flag("", "Select", ref_row()), "")


class TestComputeResultFlagDispatch(unittest.TestCase):
	def test_text_data_type_has_no_flag(self):
		doc = observation(permitted_data_type="Text", result_data="50")
		self.assertEqual(compute_result_flag(doc, template_with(GLUCOSE)), "")

	def test_non_laboratory_has_no_flag(self):
		doc = observation(observation_category="Vital Signs", result_data="500")
		self.assertEqual(compute_result_flag(doc, template_with(GLUCOSE)), "")

	def test_component_observation_has_no_flag(self):
		doc = observation(has_component=1, result_data="500")
		self.assertEqual(compute_result_flag(doc, template_with(GLUCOSE)), "")

	def test_no_matching_row_has_no_flag(self):
		doc = observation(gender="Male", result_data="500")
		row = ref_row(applies_to="Female", normal_from=1, normal_to=2)
		self.assertEqual(compute_result_flag(doc, template_with(row)), "")

	def test_numeric_dispatch_uses_result_data(self):
		doc = observation(result_data="500")
		self.assertEqual(compute_result_flag(doc, template_with(GLUCOSE)), "Critical")

	def test_select_dispatch_uses_result_select(self):
		row = ref_row(critical_select="Positive")
		doc = observation(permitted_data_type="Select", result_select="Positive")
		self.assertEqual(compute_result_flag(doc, template_with(row)), "Critical")

	def test_boolean_dispatch_uses_result_boolean(self):
		row = ref_row(abnormal_boolean_value="Yes")
		doc = observation(permitted_data_type="Boolean", result_boolean="Yes")
		self.assertEqual(compute_result_flag(doc, template_with(row)), "Abnormal")
