# Copyright (c) 2026 Turan Furkan Topak
# SPDX-License-Identifier: LGPL-2.1-or-later

import unittest

from freecad.camed.gcode_state import ProgramState
from freecad.camed.gcode_syntax import CodeError


class ProgramStateTests(unittest.TestCase):
    def test_modes_and_feed_update_without_moving_the_tool(self):
        state = ProgramState()
        state.apply_modes({'F': 10}, [20, 91, 18, 99], 1)
        self.assertEqual(
            (state.scale, state.absolute, state.plane, state.retract_mode), (25.4, False, 18, 99)
        )
        self.assertEqual(state.feed, 254)
        self.assertEqual(state.position, dict(X=0, Y=0, Z=0))

    def test_motion_and_source_snapshots_remain_independent(self):
        state = ProgramState(tool=1, selected_tool=1)
        self.assertEqual(list(state.block('G1 X10 F100', 1)), ['G1 X10 F100'])
        snapshot = state.snapshot('G1 X10 F100', 1)
        self.assertEqual(list(state.block('Y5', 2)), ['G1 Y5 F100'])
        self.assertEqual(snapshot.position, (10, 0, 0))
        self.assertEqual(state.position, dict(X=10, Y=5, Z=0))

    def test_each_program_owns_its_mutable_state(self):
        first, second = ProgramState(), ProgramState()
        list(first.block('G0 X20', 1))
        first.cycle_parameters['Q'] = 2
        self.assertEqual(second.position, dict(X=0, Y=0, Z=0))
        self.assertEqual(second.cycle_parameters, {})
        self.assertEqual(second.notices, [])

    def test_tool_preselection_does_not_change_active_tool(self):
        state = ProgramState(tool=1, selected_tool=1, tool_numbers={1: 1, 7: 1})
        list(state.block('T7', 1))
        self.assertEqual((state.tool, state.selected_tool), (1, 7))
        list(state.block('M6', 2))
        self.assertEqual(state.tool, 7)

    def test_program_end_ignores_incomplete_trailing_code(self):
        state = ProgramState()
        list(state.block('M30', 1))
        self.assertEqual(list(state.block('G1 X(', 2)), ['(after program end)'])

    def test_invalid_modal_group_is_rejected_before_moving(self):
        state = ProgramState()
        with self.assertRaises(CodeError):
            list(state.block('G0 G1 X20', 1))
        self.assertFalse(state.moved)
        self.assertIsNone(state.motion)

    def test_program_end_on_dwell_stops_following_motion(self):
        from freecad.camed.validation import preview

        for end in ('M2', 'M30'):
            with self.subTest(end=end):
                result = preview(f'G0 X1 M3\nG4 P1 {end}\nG1 X30 F100')
                self.assertIsNone(result.error)
                self.assertEqual(
                    result.lines, ['G0 X1', '(dwell; geometry unchanged)', '(after program end)']
                )
                self.assertTrue(result.states[1].ended)
                self.assertEqual(result.states[1].spindle_mode, 5)
                self.assertEqual(result.states[-1].position, (1, 0, 0))

    def test_duplicate_percent_delimiter_closes_the_program(self):
        from freecad.camed.validation import preview

        result = preview('%\nG0 X1\n%\nG0 X2')
        self.assertIsNone(result.error)
        self.assertEqual(result.lines[-1], '(after program end)')

    def test_program_number_header_after_motion_is_rejected(self):
        from freecad.camed.validation import preview

        result = preview('G0 X1\n%100')
        self.assertEqual(result.error.line, 2)

    def test_work_offset_change_after_motion_is_rejected(self):
        from freecad.camed.validation import preview

        result = preview('G54 G0 X1\nG55')
        self.assertEqual(result.error.line, 2)
        self.assertIsNone(preview('G54\nG0 X1').error)
        self.assertTrue(any('work coordinates' in notice for notice in preview('G54\nG0 X1').notices))

    def test_length_and_radius_offsets_require_their_g_codes(self):
        state = ProgramState()
        for block in ('H1', 'D1'):
            with self.subTest(block=block), self.assertRaises(CodeError):
                list(state.block(block, 1))
        list(state.block('G43 H1', 2))
        list(state.block('G40 D1', 3))
        self.assertTrue(any('tool length' in notice for notice in state.notices))

    def test_dwell_requires_exactly_one_non_negative_value(self):
        state = ProgramState()
        for block in ('G4', 'G4 P1 X2', 'G4 P-1', 'G81 G4 P1'):
            with self.subTest(block=block), self.assertRaises(CodeError):
                list(state.block(block, 1))
        self.assertEqual(list(state.block('G4 P1', 2)), ['(dwell; geometry unchanged)'])

    def test_duplicate_tool_assignment_is_rejected(self):
        state = ProgramState(tool_numbers={1: 2})
        with self.assertRaises(CodeError):
            list(state.block('T1 M6', 1))
        state = ProgramState(tool=1, tool_numbers={1: 2})
        with self.assertRaises(CodeError):
            list(state.block('G1 X1 F100', 2))

    def test_undefined_tool_is_reported_once(self):
        state = ProgramState(tool=7, tool_numbers={})
        for number in (1, 2):
            list(state.block(f'G1 X{number} F100', number))
        self.assertEqual(len(state.notices), 1)
        self.assertIn('T7', state.notices[0])

    def test_cycle_parameter_rules_are_enforced_before_expansion(self):
        for block in (
            'G81 Q1 Z-5 R1 F100',
            'G81 P1 Z-5 R1 F100',
            'G91 G81 Z-5 R1 F100',
            'G81 Z-5 R1 F100 I1',
            'G18 G81 Z-5 R1 F100',
            'G0 Z5\nG81 Z-5',
        ):
            with self.subTest(block=block), self.assertRaises(CodeError):
                list(ProgramState().block(block, 1))

    def test_q_and_p_are_restricted_outside_cycles(self):
        state = ProgramState()
        with self.assertRaises(CodeError):
            list(state.block('G1 Q1', 1))
        with self.assertRaises(CodeError):
            list(state.block('G1 P1', 2))
        with self.assertRaises(CodeError):
            list(state.block('G64 P-1', 3))
        self.assertEqual(list(state.block('G64 P1', 4)), ['(mode or machine metadata; geometry unchanged)'])

    def test_modal_coordinates_require_a_motion_mode(self):
        with self.assertRaises(CodeError):
            list(ProgramState().block('X10', 1))

    def test_center_words_are_only_valid_for_arcs(self):
        state = ProgramState()
        list(state.block('G1 X1 F100', 1))
        for word in ('I1', 'J1', 'R1'):
            with self.subTest(word=word), self.assertRaises(CodeError):
                list(state.block(f'G1 X2 {word}', 2))

    def test_cycle_expansion_failure_becomes_a_code_error(self):
        from unittest.mock import patch

        from freecad.camed.validation import preview

        with patch('freecad.camed.drill_cycles.expand', side_effect=ValueError('bad cycle')):
            result = preview('G0 Z5\nG81 Z-5 R1 F100')
        self.assertEqual(result.error.line, 2)
        self.assertIn('bad cycle', str(result.error))

    def test_cycle_dwell_and_motion_update_the_position(self):
        from unittest.mock import patch

        from freecad.camed.validation import preview

        commands = [('G4', {'P': 0.2}), ('G1', {'Z': -5.0}), ('G0', {'Z': 1.0})]
        with patch('freecad.camed.drill_cycles.expand', return_value=commands):
            result = preview('G0 Z5\nG82 Z-5 R1 P0.2 F100\nG80')
        self.assertIsNone(result.error)
        self.assertIn('(dwell; geometry unchanged)', result.lines)
        self.assertEqual(result.states[-1].position, (0, 0, 1))
