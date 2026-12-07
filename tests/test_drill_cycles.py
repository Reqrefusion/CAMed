# Copyright (c) 2026 Turan Furkan Topak
# SPDX-License-Identifier: LGPL-2.1-or-later

"""Drilling-cycle adapter: input validation and native expander results."""

import sys
import types
import unittest
from unittest.mock import Mock, patch

from freecad.camed.drill_cycles import expand

POSITION = {'X': 0.0, 'Y': 0.0, 'Z': 5.0}


def params(**values):
    base = dict(X=0.0, Y=0.0, Z=-5.0, R=2.0, F=100.0)
    base.update(values)
    return base


class Command:
    def __init__(self, name, parameters=None):
        self.Name = name
        self.Parameters = parameters or {}


class Expander:
    def __init__(self, commands):
        self.commands = commands
        self.expand = Mock(return_value=commands)

    def expand_command(self, command, strict=False):
        self.command = command
        self.strict = strict
        return self.commands


class DrillCycleTests(unittest.TestCase):
    def install_native(self, commands):
        path = types.ModuleType('Path')
        path.Command = Command
        machine = types.ModuleType('Path.Base.MachineState')
        machine.MachineState = lambda position: dict(position)
        post = types.ModuleType('Path.Post')
        expander_module = types.ModuleType('Path.Post.DrillCycleExpander')
        engine = Expander(commands)
        expander_module.DrillCycleExpander = lambda state: engine
        modules = {
            'Path': path,
            'Path.Base': types.ModuleType('Path.Base'),
            'Path.Base.MachineState': machine,
            'Path.Post': post,
            'Path.Post.DrillCycleExpander': expander_module,
        }
        patcher = patch.dict(sys.modules, modules)
        patcher.start()
        self.addCleanup(patcher.stop)
        return engine

    def test_invalid_values_are_rejected_before_freecad_is_imported(self):
        cases = (
            (POSITION, params(Z=float('nan'))),
            (POSITION, params(Z=2.0)),
            (POSITION, params(F=0.0)),
            ({'X': float('inf'), 'Y': 0.0, 'Z': 5.0}, params()),
        )
        for position, values in cases:
            with self.subTest(position=position, values=values), self.assertRaises(ValueError):
                expand(81, values, position, 5.0, 98)

    def test_peck_cycles_require_a_measurable_q(self):
        for q in (0, -1, 0.000001):
            with self.subTest(q=q), self.assertRaises(ValueError):
                expand(83, params(Q=q), POSITION, 5.0, 98)
        with self.assertRaises(ValueError):
            expand(73, params(Q=0.0001), POSITION, 5.0, 98)

    def test_negative_dwell_is_rejected(self):
        with self.assertRaises(ValueError):
            expand(82, params(P=-0.1), POSITION, 5.0, 98)

    def test_missing_freecad_expander_is_reported_as_value_error(self):
        patcher = patch.dict(sys.modules, {'Path': None})
        patcher.start()
        self.addCleanup(patcher.stop)
        with self.assertRaises(ValueError):
            expand(81, params(), POSITION, 5.0, 98)

    def test_expanded_motions_are_normalized(self):
        engine = self.install_native(
            [
                Command('G0', {'Z': 2.0}),
                Command('G1', {'Z': -5.0, 'F': 100.0}),
                Command('G0', {'Z': 5.0}),
            ]
        )
        result = expand(81, params(), POSITION, 5.0, 98)
        self.assertEqual(result, [('G0', {'Z': 2.0}), ('G1', {'Z': -5.0, 'F': 100.0}), ('G0', {'Z': 5.0})])
        self.assertFalse(engine.strict)

    def test_g98_retracts_to_initial_plane_and_g99_to_r(self):
        commands = [Command('G1', {'Z': -5.0}), Command('G0', {'Z': 5.0})]
        self.install_native(commands)
        self.assertEqual(
            expand(81, params(), POSITION, 10.0, 98)[-1], ('G0', {'X': 0.0, 'Y': 0.0, 'Z': 10.0})
        )
        self.assertEqual(expand(81, params(), POSITION, 10.0, 99)[-1], ('G0', {'X': 0.0, 'Y': 0.0, 'Z': 2.0}))

    def test_unexpected_or_empty_native_output_is_rejected(self):
        self.install_native([])
        with self.assertRaises(ValueError):
            expand(81, params(), POSITION, 5.0, 98)
        self.install_native([Command('G2', {'X': 1.0})])
        with self.assertRaises(ValueError):
            expand(81, params(), POSITION, 5.0, 98)
        self.install_native([Command('G1', {'Z': float('nan')})])
        with self.assertRaises(ValueError):
            expand(81, params(), POSITION, 5.0, 98)


if __name__ == '__main__':
    unittest.main()
