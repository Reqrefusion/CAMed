# Copyright (c) 2026 Turan Furkan Topak
# SPDX-License-Identifier: LGPL-2.1-or-later

"""Run from the FreeCAD distribution's python.exe (no GUI or user files needed)."""

import os

import FreeCAD  # noqa: F401 - initialize the embedded interpreter before other imports
from freecad_test_environment import configure_test_paths, run_suite

root = configure_test_paths()

os.environ['CAMEDITOR_FREECAD_TESTS'] = '1'
raise SystemExit(run_suite(root, 'test_freecad_runtime.py'))
