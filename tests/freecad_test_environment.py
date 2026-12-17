# Copyright (c) 2026 Turan Furkan Topak
# SPDX-License-Identifier: LGPL-2.1-or-later

"""Load the checkout under test even when FreeCAD preloads the installed addon."""

import os
import sys
from pathlib import Path


def configure_test_paths():
    home = Path(os.environ.get('FREECAD_HOME', Path(sys.executable).resolve().parent.parent))
    root = Path(__file__).resolve().parents[1]
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root))
    sys.path.extend([str(home / 'lib'), str(home / 'Ext'), str(home / 'Mod/CAM')])
    # FreeCAD can pre-import the installed addon. Always test this source tree.
    import freecad

    freecad.__path__ = [str(root / 'freecad'), *list(freecad.__path__)]
    for module_name in list(sys.modules):
        if module_name == 'freecad.camed' or module_name.startswith('freecad.camed.'):
            del sys.modules[module_name]
    vars(freecad).pop('camed', None)
    from freecad import camed

    assert Path(camed.__file__).resolve() == (root / 'freecad/camed/__init__.py').resolve()
    return root


def run_suite(root, pattern):
    # FreeCAD startup can remove unittest from the entry script's globals.
    import unittest

    suite = unittest.defaultTestLoader.discover(str(root / 'tests'), pattern=pattern)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1
