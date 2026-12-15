"""Run doctests on choices.py, declarative.py and helpers.py"""

import doctest
import sys
from . import choices, declarative, helpers

failures = 0

failures += doctest.testmod(m=choices, report=True)[0]
failures += doctest.testmod(m=declarative, report=True)[0]
failures += doctest.testmod(m=helpers, report=True)[0]

if failures > 0:
    sys.exit(1)
