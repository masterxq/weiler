# SPDX-License-Identifier: GPL-2.0-or-later
"""Unit tests of the generators: python3 -B -m unittest discover -s tools/freedata/tests -t tools/freedata"""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
REPO = os.path.normpath(os.path.join(HERE, '..', '..'))
