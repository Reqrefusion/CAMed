# Copyright (c) 2026 Turan Furkan Topak
# SPDX-License-Identifier: LGPL-2.1-or-later

import sys
import types
import unittest
from dataclasses import replace
from unittest.mock import patch

from freecad.camed.cycle_builder import CycleSpec, build_block, insertion_context


class CycleBuilderTests(unittest.TestCase):
    def test_defaults_and_all_supported_cycles(self):
        for cycle in (73, 81, 82, 83):
            replace(CycleSpec(), cycle=cycle).validate()

    def test_bad_dimensions_and_feed_are_rejected(self):
        for values in (
            {'depth': 2},
            {'clearance': 1},
            {'feed': 0},
            {'feed': float('nan')},
            {'holes': ()},
            {'holes': ((float('inf'), 0),)},
            {'cycle': 84},
            {'return_mode': 0},
            {'tool_number': -1},
            {'tool_number': 2.5},
            {'tool_number': 10001},
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                replace(CycleSpec(), **values).validate()

    def test_peck_and_dwell_checks_apply_to_their_cycle(self):
        for values in (
            {'cycle': 83, 'peck': 0},
            {'cycle': 73, 'peck': 0.000001},
            {'cycle': 82, 'dwell': 0},
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                replace(CycleSpec(), **values).validate()
        replace(CycleSpec(), cycle=81, peck=0, dwell=0).validate()

    def test_values_that_become_invalid_at_output_precision_are_rejected(self):
        for spec, message in (
            (replace(CycleSpec(), depth=1.9999), "Hole bottom"),
            (replace(CycleSpec(), feed=0.0001), "Feed rate"),
            (replace(CycleSpec(), cycle=82, dwell=0.0001), "Dwell"),
        ):
            with self.subTest(spec=spec), self.assertRaisesRegex(ValueError, message):
                build_block(spec)

    def test_prefix_modes_are_captured_for_restoring_following_program(self):
        text = 'G20 G91 G18 G99\nG1 X1 F10\nY1\nM30'
        start, context = insertion_context(text, text.index('Y1') + 1)
        self.assertEqual(start, text.index('Y1'))
        self.assertEqual(context.scale, 25.4)
        self.assertFalse(context.absolute)
        self.assertEqual(context.plane, 18)
        self.assertEqual(context.retract_mode, 99)
        self.assertEqual(context.modal_motion, 1)
        self.assertEqual(context.feed, 254)
        self.assertEqual(context.position, (25.4, 0, 0))

    def test_insertion_before_program_end_is_allowed_but_after_is_not(self):
        text = 'G0 Z5\nM30\n'
        self.assertEqual(insertion_context(text, text.index('M30'))[0], text.index('M30'))
        with self.assertRaises(ValueError):
            insertion_context(text, len(text))
        with self.assertRaises(ValueError):
            insertion_context('%\nG0 Z5\n%\n', 12)

    def test_error_before_insertion_is_refused_but_error_after_is_untouched(self):
        with self.assertRaises(ValueError):
            insertion_context('G1 X\nG0 Z5', 6)
        self.assertEqual(insertion_context('G1 X\nG0 Z5', 0)[0], 0)

    def test_empty_and_unicode_sources_insert_at_whole_line_boundary(self):
        self.assertEqual(insertion_context('', 0)[0], 0)
        text = '(🛠 ölçü)\nG0 Z5\nM30'
        start, context = insertion_context(text, text.index('G0') + 3)
        self.assertEqual(start, text.index('G0'))
        self.assertEqual(context.position, (0, 0, 0))


class Command:
    def __init__(self, name, parameters):
        self.Name = name
        self.Parameters = parameters


class NativeGeneratorTests(unittest.TestCase):
    def install(self, generate):
        part = types.ModuleType('Part')
        part.makeLine = lambda start, end: (start, end)
        path = types.ModuleType('Path')
        path.Command = Command
        generator = types.ModuleType('Path.Base.Generator')
        drill = types.ModuleType('Path.Base.Generator.drill')
        drill.generate = generate
        generator.drill = drill
        machine = types.ModuleType('Path.Base.MachineState')
        machine.MachineState = lambda start: start
        expander_module = types.ModuleType('Path.Post.DrillCycleExpander')

        class Expander:
            def __init__(self, state):
                pass

            def expand_command(self, command, strict=False):
                parameters = command.Parameters
                return [
                    Command('G0', {'Z': parameters['R']}),
                    Command('G1', {'Z': parameters['Z']}),
                    Command('G0', {'Z': parameters['R']}),
                ]

        expander_module.DrillCycleExpander = Expander
        freecad = types.ModuleType('FreeCAD')
        freecad.Vector = lambda x, y, z: (x, y, z)
        modules = {
            'Part': part,
            'Path': path,
            'Path.Base': types.ModuleType('Path.Base'),
            'Path.Base.Generator': generator,
            'Path.Base.Generator.drill': drill,
            'Path.Base.MachineState': machine,
            'Path.Post': types.ModuleType('Path.Post'),
            'Path.Post.DrillCycleExpander': expander_module,
            'FreeCAD': freecad,
        }
        patcher = patch.dict(sys.modules, modules)
        patcher.start()
        self.addCleanup(patcher.stop)

    def generate(self, edge, **kwargs):
        start, end = edge
        return [Command('G81', {'X': end[0], 'Y': end[1], 'Z': end[2], 'R': kwargs['retractheight']})]

    def test_block_contains_one_cycle_per_hole_and_restores_the_program(self):
        self.install(self.generate)
        text = build_block(CycleSpec(holes=((1, 2), (3, 4)), tool_number=1))
        lines = text.splitlines()
        self.assertEqual(lines[:3], ['(Drilling cycle)', 'G21 G90 G17', 'G0 Z5'])
        self.assertIn('T1 M6', lines)
        self.assertIn('G98', lines)
        self.assertEqual(
            [line for line in lines if line.startswith('G81')],
            ['G81 X1 Y2 Z-5 R2 F120', 'G81 X3 Y4 Z-5 R2 F120'],
        )
        self.assertEqual(lines[-3:], ['G80', 'G0 Z5', '(End drilling cycle)'])

    def test_context_modes_and_feed_are_restored_after_the_block(self):
        self.install(self.generate)
        text = 'G20 G91 G18 G99\nG1 X1 F10\nY1\nM30'
        _, context = insertion_context(text, text.index('Y1') + 1)
        lines = build_block(CycleSpec(), context).splitlines()
        self.assertEqual(lines[-2], 'G20 G91 G18 G99 G1 F10')

    def test_unexpected_generator_output_is_rejected(self):
        self.install(lambda edge, **kwargs: [Command('G82', {})])
        with self.assertRaises(ValueError):
            build_block(CycleSpec())

    def test_missing_freecad_generator_is_reported(self):
        with patch.dict(sys.modules, {'Part': None}):
            with self.assertRaises(ValueError):
                build_block(CycleSpec())
