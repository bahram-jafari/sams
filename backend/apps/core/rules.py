"""Pure business rules (no Django imports) so they can be unit-tested directly.

Realizes BR-ATT-002/003, BR-GRADE-002/003/005, BR-EXAM-002 to 004, BR-COURSE-005 and FR-AUTH-006.
"""
import re
from decimal import ROUND_HALF_UP, Decimal

TWO = Decimal('0.01')
ONE = Decimal('0.1')

ASSIGNMENT, MIDTERM, FINAL, OTHER = 'assignment', 'midterm', 'final', 'other'
CATEGORIES = (ASSIGNMENT, MIDTERM, FINAL, OTHER)
EXAM_TYPE_CATEGORY = {'MIDTERM': MIDTERM, 'FINAL': FINAL, 'QUIZ': OTHER, 'OTHER': OTHER}


def q2(value):
    """Two decimals, ROUND_HALF_UP (D-12)."""
    return Decimal(value).quantize(TWO, rounding=ROUND_HALF_UP)


def q1(value):
    return Decimal(value).quantize(ONE, rounding=ROUND_HALF_UP)


def attendance_percentage(attended, counted):
    """BR-ATT-002: (PRESENT + LATE) / (recorded - EXCUSED) * 100, one decimal; None means N/A."""
    if not counted:
        return None
    return q1(Decimal(attended) * 100 / Decimal(counted))


def is_low_attendance(pct, threshold):
    """BR-ATT-003: strictly below the course threshold."""
    return pct is not None and pct < Decimal(threshold)


def intervals_overlap(a_start, a_end, b_start, b_end):
    """Two intervals overlap when a.start < b.end and a.end > b.start; touching ends do not overlap."""
    return a_start < b_end and a_end > b_start


def schedule_has_overlap(slots):
    """slots: iterable of (weekday, start, end). BR-COURSE-005."""
    ordered = sorted(slots, key=lambda s: (s[0], s[1]))
    for prev, nxt in zip(ordered, ordered[1:]):
        if prev[0] == nxt[0] and nxt[1] < prev[2]:
            return True
    return False


def category_for(component_type, exam_type=None):
    if component_type == 'ASSIGNMENT':
        return ASSIGNMENT
    return EXAM_TYPE_CATEGORY[exam_type]


def weights_valid(weights):
    values = [Decimal(weights[c]) for c in CATEGORIES]
    return all(Decimal(0) <= v <= Decimal(100) for v in values) and sum(values) == Decimal(100)


def course_percentage(grades, weights):
    """BR-GRADE-002/003.

    grades: iterable of (category, marks, max_marks); weights: dict category -> weight.
    With every weighted category present the divisor is 100 (final). When some categories have no grade
    yet, the weights of the present categories are rescaled (PROVISIONAL). Returns None when nothing counts.
    """
    sums = {}
    for category, marks, max_marks in grades:
        s = sums.setdefault(category, [Decimal(0), Decimal(0)])
        s[0] += Decimal(marks)
        s[1] += Decimal(max_marks)
    used = {c: Decimal(w) for c, w in weights.items() if Decimal(w) > 0 and c in sums and sums[c][1] > 0}
    if not used:
        return None
    total_w = sum(used.values())
    total = sum((sums[c][0] / sums[c][1] * 100) * w for c, w in used.items()) / total_w
    return q2(total)


def letter_for(percentage, bands):
    """BR-GRADE-005: bands is an iterable of (min_percent, letter); highest min <= percentage wins."""
    if percentage is None:
        return None
    for min_percent, letter in sorted(bands, key=lambda b: Decimal(b[0]), reverse=True):
        if Decimal(percentage) >= Decimal(min_percent):
            return letter
    return None


def bands_valid(bands):
    """FR-GRADE-013: unique letters and minimums, within 0..100, and one band starting at 0."""
    mins = [Decimal(b[0]) for b in bands]
    letters = [b[1] for b in bands]
    return (bool(bands) and len(set(mins)) == len(mins) and len(set(letters)) == len(letters)
            and all(Decimal(0) <= m <= Decimal(100) for m in mins) and Decimal(0) in mins)


def password_policy_errors(password, min_length=10):
    """FR-AUTH-006: length, upper case, lower case, digit."""
    errors = []
    if len(password) < min_length:
        errors.append(f'Use at least {min_length} characters.')
    if not re.search(r'[A-Z]', password):
        errors.append('Add an upper-case letter.')
    if not re.search(r'[a-z]', password):
        errors.append('Add a lower-case letter.')
    if not re.search(r'\d', password):
        errors.append('Add a digit.')
    return errors
