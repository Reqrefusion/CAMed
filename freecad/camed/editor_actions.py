# Copyright (c) 2026 Turan Furkan Topak
# SPDX-License-Identifier: LGPL-2.1-or-later

"""Commands exposed in CAMed menus; search is available through shortcuts."""

from .i18n import tr

# Translate when FreeCAD or the editor asks for the resources.
ACTION_SPECS = {
    'Sections': lambda: (
        tr('Program sections'),
        'Ctrl+Alt+O',
        ':/icons/tree-doc-multi.svg',
        tr('Show or hide program sections'),
        'Alter3DView',
    ),
    'Renumber': lambda: (
        tr('Number lines'),
        None,
        ':/icons/Param_Int.svg',
        tr('Number the selection or program as N10, N20…'),
        'AlterDoc',
    ),
    'RemoveNumbers': lambda: (
        tr('Remove line numbers'),
        None,
        ':/icons/Param_Int.svg',
        tr('Remove N line numbers from the selection or program'),
        'AlterDoc',
    ),
}


def action_groups():
    return (
        (tr('Line numbers'), ('Renumber', 'RemoveNumbers')),
        (tr('View'), ('Sections',)),
    )
