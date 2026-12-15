"""Little helper application to improve django choices (for fields)"""
from configparser import ConfigParser
from importlib.metadata import PackageNotFoundError, version as _distribution_version
from os import path

from .choices import Choices, OrderedChoices, AutoDisplayChoices, AutoChoices
from .declarative import ChoicesClass, Choice, Subset

__all__ = [
    'Choices',
    'OrderedChoices',
    'AutoDisplayChoices',
    'AutoChoices',
    'ChoicesClass',
    'Choice',
    'Subset',
    'EXACT_VERSION',
    'VERSION',
]


def _extract_version(package_name: str) -> str:
    try:
        # if package is installed
        version = _distribution_version(package_name)
    except PackageNotFoundError:
        # if not installed, so we must be in source, with ``setup.cfg`` available
        _conf = ConfigParser()
        _conf.read(path.join(path.dirname(__file__), '..', 'setup.cfg'))
        version = _conf['metadata']['version']

    return version


EXACT_VERSION: str = _extract_version('django-extended-choices')
VERSION: tuple[int, ...] = tuple(int(part) for part in EXACT_VERSION.split('.') if part.isnumeric())
