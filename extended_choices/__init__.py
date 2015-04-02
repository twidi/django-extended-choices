"""Little helper application to improve django choices (for fields)"""

from __future__ import unicode_literals

from builtins import map

from .choices import Choices

VERSION = (0, 3, 99)

__author__ = 'Stephane "Twidi" Ange;'
__contact__ = "s.angel@twidi.com"
__homepage__ = "https://pypi.python.org/pypi/django-extended-choices"
__version__ = ".".join(map(str, VERSION))