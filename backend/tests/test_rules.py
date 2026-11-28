"""Unit tests for the pure business rules. They need neither Django nor a database."""
import os
import sys
import unittest
from datetime import time
from decimal import Decimal as D

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location('rules', os.path.join(os.path.dirname(__file__), '..', 'apps', 'core', 'rules.py'))
rules = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rules)

BANDS = [(D(90), 'A'), (D(80), 'B'), (D(70), 'C'), (D(60), 'D'), (D(50), 'E'), (D(0), 'F')]
WEIGHTS = {'assignment': D(30), 'midterm': D(20), 'final': D(50), 'other': D(0)}


class AttendanceRules(unittest.TestCase):
    def test_tc_att_006_srs_example(self):                      # 15 present, 2 late, 1 excused, 2 absent
        self.assertEqual(rules.attendance_percentage(17, 19), D('89.5'))

    def test_no_sessions_is_not_available(self):
        self.assertIsNone(rules.attendance_percentage(0, 0))

    def test_tc_att_007_low_is_strictly_below_threshold(self):
        self.assertTrue(rules.is_low_attendance(D('74.9'), D(75)))
        self.assertFalse(rules.is_low_attendance(D('75.0'), D(75)))
        self.assertFalse(rules.is_low_attendance(None, D(75)))


class ExamRules(unittest.TestCase):
    def test_tc_exam_003_overlap_boundaries(self):
        self.assertTrue(rules.intervals_overlap(time(9), time(11), time(10), time(12)))
        self.assertFalse(rules.intervals_overlap(time(9), time(11), time(11), time(12)))   # touching ends
        self.assertTrue(rules.intervals_overlap(time(9), time(12), time(10), time(11)))    # containment


class ScheduleRules(unittest.TestCase):
    def test_overlap_within_one_weekday_only(self):
        self.assertTrue(rules.schedule_has_overlap([(1, time(9), time(11)), (1, time(10), time(12))]))
        self.assertFalse(rules.schedule_has_overlap([(1, time(9), time(11)), (2, time(10), time(12))]))
        self.assertFalse(rules.schedule_has_overlap([(1, time(9), time(10)), (1, time(10), time(11))]))


class GradeRules(unittest.TestCase):
    GRADES = [('assignment', D(40), D(50)), ('assignment', D(45), D(50)), ('midterm', D(72), D(100)),
              ('final', D(80), D(100))]

    def test_tc_grade_007_srs_example_is_79_90_and_letter_c(self):
        pct = rules.course_percentage(self.GRADES, WEIGHTS)
        self.assertEqual(pct, D('79.90'))
        self.assertEqual(rules.letter_for(pct, BANDS), 'C')           # below the B band of 80

    def test_provisional_total_rescales_present_categories(self):
        pct = rules.course_percentage(self.GRADES[:2], WEIGHTS)       # only assignments graded: 85 %
        self.assertEqual(pct, D('85.00'))

    def test_nothing_graded_is_none(self):
        self.assertIsNone(rules.course_percentage([], WEIGHTS))

    def test_zero_weight_category_is_ignored(self):
        pct = rules.course_percentage([('other', D(10), D(10))] + self.GRADES, WEIGHTS)
        self.assertEqual(pct, D('79.90'))

    def test_rounding_is_half_up(self):
        self.assertEqual(rules.q2(D('79.895')), D('79.90'))
        self.assertEqual(rules.q2(D('79.894')), D('79.89'))

    def test_letter_boundaries(self):
        self.assertEqual(rules.letter_for(D('90.00'), BANDS), 'A')
        self.assertEqual(rules.letter_for(D('89.99'), BANDS), 'B')
        self.assertEqual(rules.letter_for(D('0.00'), BANDS), 'F')

    def test_weights_must_sum_to_100(self):
        self.assertTrue(rules.weights_valid(WEIGHTS))
        self.assertFalse(rules.weights_valid({**WEIGHTS, 'final': D(40)}))
        self.assertFalse(rules.weights_valid({**WEIGHTS, 'final': D(-50), 'midterm': D(120)}))

    def test_bands_need_a_zero_band_and_unique_values(self):
        self.assertTrue(rules.bands_valid(BANDS))
        self.assertFalse(rules.bands_valid([(D(90), 'A'), (D(50), 'B')]))
        self.assertFalse(rules.bands_valid([(D(0), 'A'), (D(0), 'B')]))
        self.assertFalse(rules.bands_valid([(D(0), 'A'), (D(50), 'A')]))

    def test_category_mapping(self):
        self.assertEqual(rules.category_for('ASSIGNMENT'), 'assignment')
        self.assertEqual(rules.category_for('EXAM', 'QUIZ'), 'other')
        self.assertEqual(rules.category_for('EXAM', 'MIDTERM'), 'midterm')


class PasswordRules(unittest.TestCase):
    def test_tc_auth_006_policy(self):
        self.assertEqual(rules.password_policy_errors('Abcdefghi1'), [])
        self.assertTrue(rules.password_policy_errors('short1A'))
        self.assertTrue(rules.password_policy_errors('alllowercase1'))
        self.assertTrue(rules.password_policy_errors('ALLUPPERCASE1'))
        self.assertTrue(rules.password_policy_errors('NoDigitsHere'))


if __name__ == '__main__':
    unittest.main()
