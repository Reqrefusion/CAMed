# Copyright (c) 2026 Turan Furkan Topak
# SPDX-License-Identifier: LGPL-2.1-or-later

"""Syntax, word and arc-geometry diagnostics from the G-code preview."""

import unittest

from freecad.camed.validation import preview


class SyntaxDiagnosticTests(unittest.TestCase):
    def assertError(self, code):
        result = preview(code)
        self.assertIsNotNone(result.error, code)
        return result.error

    def test_unbalanced_comment_parentheses_are_reported(self):
        self.assertError('G1 X1 )')
        self.assertError('G1 X1 (note')

    def test_line_numbers_and_words_must_be_valid_numbers(self):
        for code in ('N-1 G0 X1', 'N1.5 G0 X1', 'G0 X' + '9' * 400, 'G1 X'):
            with self.subTest(code=code):
                self.assertError(code)

    def test_unsupported_letters_and_repeated_parameters_are_reported(self):
        self.assertError('G0 A1')
        self.assertError('G1 X1 X2')

    def test_tool_spindle_and_axis_words_are_range_checked(self):
        for code in ('T1.5', 'H-1', 'D2.5', 'S-1'):
            with self.subTest(code=code):
                self.assertError(code)

    def test_repeated_or_conflicting_m_codes_are_reported(self):
        self.assertError('M3 M3')
        self.assertError('M3 M4')

    def test_unsupported_and_compensated_g_codes_are_reported(self):
        self.assertError('G7')
        self.assertError('G41')
        self.assertError('G0 G1')


class ArcGeometryTests(unittest.TestCase):
    def assertError(self, code):
        result = preview(code)
        self.assertIsNotNone(result.error, code)
        return result.error

    def test_arc_requires_a_center_and_not_two_forms_at_once(self):
        self.assertError('G2 X10')
        self.assertError('G2 X10 R5 I1')

    def test_radius_must_fit_the_chord_and_the_end_points(self):
        self.assertError('G2 X10 Y0 R1')
        self.assertError('G2 X10 Y0 I3')
        self.assertError('G0 X1 Y1\nG2 X1 Y1 R5')

    def test_absolute_center_requires_both_i_and_j(self):
        self.assertError('G90.1 G2 X8 I5')

    def test_only_the_xy_plane_is_supported(self):
        self.assertError('G18 G2 X5 R2')

    def test_full_circle_and_absolute_center_are_accepted(self):
        result = preview('G0 X0\nG2 I5 J0')
        self.assertIsNone(result.error)
        self.assertEqual(result.lines[-1], 'G2 I5 J0')
        result = preview('G0 X2\nG90.1\nG2 X8 I5 J0')
        self.assertIsNone(result.error)


if __name__ == '__main__':
    unittest.main()
