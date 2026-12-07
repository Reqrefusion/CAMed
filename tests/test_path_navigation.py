# Copyright (c) 2026 Turan Furkan Topak
# SPDX-License-Identifier: LGPL-2.1-or-later

"""Map native Path command numbers back to source lines without guessing edges."""

import sys
import types
import unittest
from unittest.mock import patch


class Command:
    def __init__(self, code):
        words = code.split()
        self.Name = words[0]
        self._code = ' '.join(words)

    def toGCode(self):
        return self._code


def operation(lines):
    return types.SimpleNamespace(Path=types.SimpleNamespace(Commands=[Command(line) for line in lines]))


class CommandSourcesTests(unittest.TestCase):
    def setUp(self):
        path = types.ModuleType('Path')
        path.Command = Command
        patcher = patch.dict(sys.modules, {'Path': path})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_exact_contiguous_sequence_maps_command_numbers_to_sources(self):
        from freecad.camed.path_navigation import command_sources

        op = operation(['G0 Z5', 'G1 X1 Y2 F100', 'G1 X3', 'G0 Z10'])
        mapping = command_sources(op, ['G1 X1 Y2 F100', 'G1 X3'], [4, None])
        self.assertEqual(mapping, {2: 4})

    def test_non_motion_commands_are_never_mapped(self):
        from freecad.camed.path_navigation import command_sources

        op = operation(['G0 Z5', 'G80', 'G0 Z10'])
        self.assertEqual(command_sources(op, ['G80'], [7]), {})

    def test_missing_or_ambiguous_sequence_returns_empty_mapping(self):
        from freecad.camed.path_navigation import command_sources

        op = operation(['G0 Z5', 'G1 X1', 'G0 Z10'])
        self.assertEqual(command_sources(op, ['G1 X2'], [3]), {})
        repeated = operation(['G1 X1', 'G1 X1', 'G1 X1'])
        self.assertEqual(command_sources(repeated, ['G1 X1', 'G1 X1'], [1, 2]), {})

    def test_length_mismatch_and_empty_input_are_rejected(self):
        from freecad.camed.path_navigation import command_sources

        op = operation(['G1 X1'])
        self.assertEqual(command_sources(op, ['G1 X1'], []), {})
        self.assertEqual(command_sources(op, [], []), {})

    def test_match_inside_a_long_repetitive_program_is_found_once(self):
        from freecad.camed.path_navigation import command_sources

        lines = ['G1 X1'] * 200 + ['G1 X2', 'G1 X3'] + ['G1 X1'] * 200
        op = operation(lines)
        mapping = command_sources(op, ['G1 X2', 'G1 X3'], [9, 10])
        self.assertEqual(mapping, {201: 9, 202: 10})


if __name__ == '__main__':
    unittest.main()
