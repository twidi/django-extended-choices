Changelog
=========

Unreleased
----------
* new class syntax to declare choices: ``ChoicesClass``, ``Choice`` and ``Subset`` (issue #31).
  Values are typed for type checkers. ``NamedExtendedChoiceFormField`` accepts a choices class.
  ``from extended_choices import *`` now also exports ``ChoicesClass``, ``Choice`` and ``Subset``
* support only the versions of Django that are officially supported by Django: 5.2, 6.0 and 6.1,
  with Python 3.10 to 3.15
* drop support for Python 2, Python < 3.10, and Django < 5.2 (use ``1.3.3`` for them)
* fix ``Choices`` with lazy translated displays (``gettext_lazy``) on Django 5.0+: they raised an
  ``AttributeError`` at import time
* fix the access by display (``displays``, ``for_display``, ``has_display``) with lazy translated
  displays, after a change of the active language: the entries were not found, and with
  ``dict_class=OrderedDict`` even the iteration on ``displays`` failed (issue #45).
  ``displays`` is now a read-only property
* ``Django>=5.2`` is now a declared dependency, and ``six`` is not a dependency anymore
* no more ``pkg_resources``/``setuptools`` at runtime to get the version (``importlib.metadata``
  instead)
* doctests work on every supported Python version
* CI on GitHub Actions instead of Travis CI
* type hints (``py.typed``, PEP 561), checked with mypy and pyright in strict mode
* the keyword arguments of the ``Choices`` classes are explicit: ``name``, ``dict_class``,
  ``mutable``, ``display_transform`` and ``value_transform``. An unknown keyword argument now
  raises a ``TypeError``: before, it was silently ignored
* ``extended_choices`` declares ``__all__``
* fix the documented type of ``*choices`` (issue #53)
* constants and subset names must be valid Python identifiers, and not keywords, to be usable as
  attributes: a ``ValueError`` is now raised when the ``Choices`` is defined (issue #52). Before,
  they were accepted (even an empty constant), but only usable with ``getattr`` or
  ``choices['...']``

Release *v1.3.3* - ``2019-04-16``
---------------------------------
* official support for Django 2.2

Release *v1.3.2* - ``2019-02-25``
---------------------------------
* replace ``future`` dependency by ``six``

Release *v1.3.1* - ``2019-01-17``
---------------------------------
* official support for Python 3.7 and Django 2.1

Release *v1.3* - ``2018-02-17``
-------------------------------
* correct inability fo ``Auto*Choices`` be able to have subsets
* `Auto*Choices` can accept entries with forced value/display
* additional attributes are now correctly (un)pickled
* additional attributes are now also accessible from constant/value/display

Release *v1.2* - ``2018-02-01``
-------------------------------
* add ``AutoChoices`` and ``AutoDisplayChoices``
* document the fourth argument to tuples to pass additional attributes
* remove support for Python 3.3
* add support for Django 2.0

Release *v1.1.2* - ``2017-09-20``
---------------------------------
* add ``__all__`` at package root
* supports Django 1.8, 1.9, 1.10 and 1.11
* follow the latests django/python support matrix
* tested on travis via tox (tests, pep8 validation and code coverage)

Release *v1.1.1* - ``2016-11-03``
---------------------------------
* make ``OrderedChoices`` available at the package root

Release *v1.1* - ``2016-11-03``
-------------------------------
* add the ``extract_subset`` method
* add the ``OrderedChoices`` subclass
* add support for Django 1.10
* drop retro-compatibility support

Release *v1.0.7* - ``2016-03-13``
---------------------------------
* ensure falsy values are considered as so

Release *v1.0.6* - ``2016-02-12``
---------------------------------
* add compatibility with "display" values set using ``ugettext_lazy``

Release *v1.0.5* - ``2015-10-14``
---------------------------------
* add compatibility with the  ``pickle`` module

Release *v1.0.4* - ``2015-05-05``
---------------------------------
* explicitly raise ``ValueError`` when using ``None`` for constant, value or display name.

Release *v1.0.3* - ``2015-05-05``
---------------------------------
* make it work again with Django ``ugettext_lazy``
* remove support for Django 1.4

Release *v1.0.2* - ``2015-05-02``
---------------------------------
* change License from GPL to BSD

Release *v1.0* - ``2015-05-01``
-------------------------------
* full rewrite
* new API
* still compatible 0.4.1
