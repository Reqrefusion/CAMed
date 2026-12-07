# Copyright (c) 2026 Turan Furkan Topak
# SPDX-License-Identifier: LGPL-2.1-or-later

"""Use FreeCAD's Qt translator; English is the untranslated source language."""

import sys
from pathlib import Path


def tr(source):
    app = sys.modules.get('FreeCAD')
    translate = getattr(getattr(app, 'Qt', None), 'translate', None)
    return translate('CAMed', source) if callable(translate) else source


def register_translations():
    import FreeCADGui as Gui

    Gui.addLanguagePath(str(Path(__file__).parent / 'resources' / 'translations'))
    Gui.updateLocale()
