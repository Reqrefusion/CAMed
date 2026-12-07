# Copyright (c) 2026 Turan Furkan Topak
# SPDX-License-Identifier: LGPL-2.1-or-later

"""Imported NC stock estimation from native motion edges, with stubs."""

import sys
import types
import unittest
from collections import namedtuple
from unittest.mock import Mock, patch

from freecad.camed.program_stock import apply_import_stock, estimate_definition

Vector = namedtuple('Vector', 'x y z')


class Box:
    def __init__(self, xmin, ymin, zmin, xmax, ymax, zmax):
        self.xmin, self.ymin, self.zmin = xmin, ymin, zmin
        self.xmax, self.ymax, self.zmax = xmax, ymax, zmax

    XMin = property(lambda self: self.xmin)
    YMin = property(lambda self: self.ymin)
    ZMin = property(lambda self: self.zmin)
    XMax = property(lambda self: self.xmax)
    YMax = property(lambda self: self.ymax)
    ZMax = property(lambda self: self.zmax)


class BoundBox:
    def __init__(self):
        self.boxes = []

    def add(self, box):
        self.boxes.append(box)

    def isValid(self):
        return bool(self.boxes)

    def _edge(self, name):
        values = [getattr(box, name) for box in self.boxes]
        return min(values) if name.endswith('Min') else max(values)

    XMin = property(lambda self: self._edge('XMin'))
    YMin = property(lambda self: self._edge('YMin'))
    ZMin = property(lambda self: self._edge('ZMin'))
    XMax = property(lambda self: self._edge('XMax'))
    YMax = property(lambda self: self._edge('YMax'))
    ZMax = property(lambda self: self._edge('ZMax'))


class Command:
    def __init__(self, line):
        self.Name = line.split()[0]
        self.line = line


def edge_for(box):
    return types.SimpleNamespace(BoundBox=box)


def result(lines, positions, tools=None, error=None):
    return types.SimpleNamespace(
        lines=lines,
        states=[types.SimpleNamespace(position=position) for position in positions],
        tools=tools if tools is not None else [1] * len(lines),
        error=error,
    )


class EstimateDefinitionTests(unittest.TestCase):
    def setUp(self):
        path = types.ModuleType('Path')
        path.Command = Command
        path.Geom = types.SimpleNamespace(edgeForCmd=self.edge_for_cmd)
        self.box = Box(0, 0, -8, 20, 10, 2)
        modules = {
            'Path': path,
            'FreeCAD': types.SimpleNamespace(Vector=Vector, BoundBox=BoundBox),
        }
        patcher = patch.dict(sys.modules, modules)
        patcher.start()
        self.addCleanup(patcher.stop)
        tool_patch = patch('freecad.camed.tool_backend.controllers', return_value=[])
        tool_patch.start()
        self.addCleanup(tool_patch.stop)

    def edge_for_cmd(self, command, position):
        return None if command.Name == 'G0' else edge_for(self.box)

    def test_parse_error_returns_no_definition(self):
        broken = result([], [], error=ValueError('bad line'))
        self.assertIsNone(estimate_definition(broken, None))

    def test_rapid_only_program_has_no_bounds(self):
        machine = result(['G0 Z5', 'G0 X1'], [(0, 0, 5), (1, 0, 5)])
        self.assertIsNone(estimate_definition(machine, None))

    def test_cut_bounds_include_margin_and_clamp_stock_top_to_zero(self):
        machine = result(['G0 Z5', 'G1 X20 Y10 Z-8 F100'], [(0, 0, 5), (20, 10, -8)])
        definition = estimate_definition(machine, None)
        self.assertIsNotNone(definition)
        self.assertEqual(definition.kind, 'box_bounds')
        bounds = definition.bounds()
        self.assertEqual((bounds.xmin, bounds.ymin, bounds.zmin), (-1, -1, -8))
        self.assertEqual((bounds.xmax, bounds.ymax, bounds.zmax), (21, 11, 0))

    def test_known_cutter_diameter_widens_the_margin(self):
        controller = types.SimpleNamespace(ToolNumber=1, Tool=types.SimpleNamespace(Diameter=6.0))
        machine = result(['G1 X20 Y10 Z-2 F100'], [(20, 10, -2)], tools=[1])
        with patch('freecad.camed.tool_backend.controllers', return_value=[controller]):
            bounds = estimate_definition(machine, object()).bounds()
        self.assertEqual((bounds.xmin, bounds.xmax), (-3, 23))

    def test_shallow_cut_keeps_at_least_one_millimeter_of_stock(self):
        self.box = Box(0, 0, -0.5, 1, 1, 0.5)
        machine = result(['G1 X1 Y1 Z-0.5 F100'], [(1, 1, -0.5)])
        bounds = estimate_definition(machine, None).bounds()
        self.assertEqual((bounds.zmin, bounds.zmax), (-1.0, 0.0))


class ApplyImportStockTests(unittest.TestCase):
    def setUp(self):
        path_scripts = types.ModuleType('PathScripts')
        path_utils = types.ModuleType('PathScripts.PathUtils')
        path_utils.findParentJob = lambda operation: 'job'
        path_scripts.PathUtils = path_utils
        self.stock_backend = types.ModuleType('freecad.camed.stock_backend')
        self.stock_backend.apply_stock = Mock()
        modules = {
            'PathScripts': path_scripts,
            'PathScripts.PathUtils': path_utils,
            'freecad.camed.stock_backend': self.stock_backend,
        }
        patcher = patch.dict(sys.modules, modules)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_definition_is_applied_with_a_predictable_label(self):
        from freecad.camed import program_stock

        stock = types.SimpleNamespace(Label='Stock')
        definition = object()
        self.stock_backend.apply_stock.return_value = stock
        with patch.object(program_stock, 'estimate_definition', return_value=definition):
            self.assertTrue(apply_import_stock(object(), object()))
        self.stock_backend.apply_stock.assert_called_once_with('job', definition, transaction=False)
        self.assertEqual(stock.Label, 'Stok · G-code tahmini')

    def test_missing_definition_reports_false(self):
        from freecad.camed import program_stock

        with patch.object(program_stock, 'estimate_definition', return_value=None):
            self.assertFalse(apply_import_stock(object(), object()))
        self.stock_backend.apply_stock.assert_not_called()


if __name__ == '__main__':
    unittest.main()
