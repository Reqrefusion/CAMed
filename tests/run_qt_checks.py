# Copyright (c) 2026 Turan Furkan Topak
# SPDX-License-Identifier: LGPL-2.1-or-later

"""Run opt-in Qt checks using FreeCAD's Python; no real user documents needed."""

import os
import sys

from freecad_test_environment import configure_test_paths, run_suite


def main():
    import FreeCAD  # noqa: F401 - initialize the embedded interpreter before Qt

    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    root = configure_test_paths()

    import PySide6

    sys.modules.setdefault('PySide', PySide6)
    os.environ['CAMEDITOR_QT_TESTS'] = '1'
    return run_suite(root, 'test_*_qt.py')


if __name__ == '__main__':
    raise SystemExit(main())
