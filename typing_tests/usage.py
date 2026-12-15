"""Check the types that users of ``extended_choices`` get, with mypy and pyright.

This file is not a test suite: type checkers check it, and running it checks that the
examples are valid at runtime too.

Each ``assert_type`` call checks the type that a type checker infers.
Each ``# type: ignore[...]`` (for mypy) and ``# pyright: ignore[...]`` (for pyright)
comment marks a line where the type checker must report an error: both type checkers
report unused ignore comments, so the check fails if the error goes away.
"""

from collections import OrderedDict
from typing import Any

from typing_extensions import assert_type

from django.conf import settings

if not settings.configured:
    settings.configure()

import django  # noqa: E402

django.setup()

from django import forms  # noqa: E402
from django.db import models  # noqa: E402
from django.utils.translation import gettext_lazy  # noqa: E402

from extended_choices import AutoChoices, AutoDisplayChoices, Choice, Choices, ChoicesClass, OrderedChoices, Subset  # noqa: E402
from extended_choices.fields import NamedExtendedChoiceFormField  # noqa: E402
from extended_choices.helpers import ChoiceEntry  # noqa: E402

# Creation of a ``Choices``, with all the accepted forms of arguments (issue #53).
STATES = Choices(
    ('ONLINE', 1, 'Online'),
    ('DRAFT', 2, 'Draft'),
    ('OFFLINE', 3, 'Offline', {'icon': 'off'}),
    name='ALL',
)
STATES.add_choices('EXTRA', ('ARCHIVED', 4, 'Archived'))
STATES.add_subset('NOT_ONLINE', ('DRAFT', 'OFFLINE'))
ORDERED = OrderedChoices(('A', 1, 'a'), dict_class=OrderedDict, mutable=False)
LAZY = Choices(('ONE', 1, gettext_lazy('one')))
FROM_LISTS = Choices(['ONE', 1, 'one'])

# Constants and subsets are dynamic attributes: they are typed as ``Any``, without errors.
assert_type(STATES.ONLINE, Any)
assert_type(STATES.NOT_ONLINE, Any)
assert STATES.ONLINE == 1

# Item access: by index (Django format), or by constant name.
assert_type(STATES[0], tuple[Any, Any])
assert_type(STATES['ONLINE'], Any)
assert STATES[0] == (1, 'Online')

# Access to the choice entries.
entry = STATES.for_constant('OFFLINE')
assert_type(entry, ChoiceEntry)
assert_type(STATES.for_value(1), ChoiceEntry)
assert_type(STATES.for_display('Draft'), ChoiceEntry)
assert_type(entry.constant, str)
assert_type(entry.value, Any)
assert_type(entry.display, Any)
assert_type(entry.choice, tuple[Any, Any])
assert_type(entry.icon, Any)
assert entry.icon == 'off'

# Dicts and lists of the ``Choices``.
assert_type(STATES.constants, dict[str, ChoiceEntry])
assert_type(STATES.values, dict[Any, ChoiceEntry])
assert_type(STATES.displays, dict[Any, ChoiceEntry])
assert_type(STATES.entries, list[ChoiceEntry])
assert_type(STATES.subsets, list[str])
assert STATES.subsets == ['ALL', 'EXTRA', 'NOT_ONLINE']
assert_type(STATES.choices, tuple[tuple[Any, Any], ...])

# Checks.
assert_type(STATES.has_constant('ONLINE'), bool)
assert_type(STATES.has_value(1), bool)
assert_type(STATES.has_display('Online'), bool)
assert_type(1 in STATES, bool)

# A subset has the type of the ``Choices`` it comes from.
AUTO = AutoChoices('BAD', ('GOOD',), value_transform=str.upper, display_transform=str.title)
assert_type(AUTO.extract_subset('BAD'), AutoChoices)
assert_type(STATES.extract_subset('ONLINE', 'DRAFT'), Choices)
assert AUTO.BAD == 'BAD'
AUTO_DISPLAY = AutoDisplayChoices(('BAD', 10), ('GOOD', 20, 'Good!'), display_transform=str.lower)
assert AUTO_DISPLAY.for_value(10).display == 'bad'

# A ``Choices`` is accepted by Django fields.
model_field = models.IntegerField(choices=STATES, default=STATES.DRAFT)
model_field_from_subset = models.IntegerField(choices=STATES.NOT_ONLINE)
form_field = forms.ChoiceField(choices=STATES)
named_field = NamedExtendedChoiceFormField(STATES, required=False)
assert named_field.clean('ONLINE') == 1


def _upper(constant: str) -> str:
    return constant.upper()


class TYPED(ChoicesClass):
    dict_class = OrderedDict
    value_transform = staticmethod(_upper)
    ONLINE = Choice(1, 'Online')
    BY_KEYWORD = Choice(value=2)
    AUTO = Choice()
    AUTO_DISPLAY = Choice(display='Auto display')
    AUTO_INT = Choice[int]()
    OFFLINE = Choice(3, 'Offline', icon='off')
    NOT_ONLINE = Subset(BY_KEYWORD, OFFLINE)


class MYPY_ONLY_ERROR(ChoicesClass):
    display_transform = _upper  # type: ignore[assignment]


class CONFIGURED(ChoicesClass):
    mutable = False
    dict_class = OrderedDict
    choices_class = OrderedChoices

    @staticmethod
    def display_transform(constant: str) -> str:
        return constant.title()

    A = Choice(1)


assert CONFIGURED.for_constant('A').display == 'A'

# Types of the class syntax: ``AUTO_INT`` is typed ``int`` but its runtime value is a ``str``.
assert_type(TYPED.ONLINE, int)
assert_type(TYPED.BY_KEYWORD, int)
assert_type(TYPED.AUTO, str)
assert_type(TYPED.AUTO_DISPLAY, str)
assert_type(TYPED.AUTO_INT, int)
assert_type(TYPED.NOT_ONLINE, Choices)
assert_type(TYPED.for_value(1), ChoiceEntry)
assert_type(TYPED.for_constant('ONLINE'), ChoiceEntry)
assert_type(TYPED.for_display('Online'), ChoiceEntry)
assert_type(TYPED.has_value(1), bool)
assert_type(TYPED.has_constant('ONLINE'), bool)
assert_type(TYPED.has_display('Online'), bool)
assert_type(1 in TYPED, bool)
assert_type(len(TYPED), int)
assert_type(TYPED[0], tuple[Any, Any])
assert_type(TYPED['ONLINE'], Any)
assert_type(list(TYPED), list[tuple[Any, Any]])
assert_type(TYPED.choices, tuple[tuple[Any, Any], ...])
assert_type(TYPED.entries, list[ChoiceEntry])
assert_type(TYPED.constants, dict[str, ChoiceEntry])
assert_type(TYPED.values, dict[Any, ChoiceEntry])
assert_type(TYPED.displays, dict[Any, ChoiceEntry])
assert_type(TYPED.subsets, list[str])
assert_type(TYPED.as_choices, Choices)
assert_type(TYPED.extract_subset('ONLINE'), Choices)
assert_type(TYPED.add_subset('ONLY_ONLINE', ['ONLINE']), None)
assert_type(TYPED.add_choices(EXTRA=Choice(9, 'Extra')), None)
assert_type(TYPED.mutable, bool)
assert_type(TYPED.choices_class, type[Choices])
assert TYPED.ONLINE == 1 and TYPED.AUTO == 'AUTO'
class_model_field = models.IntegerField(choices=TYPED, default=TYPED.ONLINE)
class_form_field = forms.ChoiceField(choices=TYPED)
class_named_field = NamedExtendedChoiceFormField(TYPED)
assert class_named_field.clean('ONLINE') == 1


def errors_that_type_checkers_must_report() -> None:
    """Never called: these lines fail at runtime too."""
    Choices(('A', 1, 'a'), nme='typo')  # type: ignore[call-arg]  # pyright: ignore[reportCallIssue]
    Choices(('A', 1, 'a'), mutable='no')  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
    STATES.for_constant(1)  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
    STATES.extract_subset(1)  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
    NamedExtendedChoiceFormField(((1, 'a'),))  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
    TYPED.ONLINE.display  # type: ignore[attr-defined]  # pyright: ignore[reportAttributeAccessIssue, reportUnknownMemberType]
    TYPED.for_constant(1)  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
    TYPED.extract_subset(1)  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
    TYPED.add_choices(X=('X', 1, 'x'))  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]

    class PlainFunctionTransform(ChoicesClass):  # pyright: ignore[reportUnusedClass]
        def display_transform(constant: str) -> str:  # type: ignore[misc, override]  # pyright: ignore[reportSelfClsParameterName, reportGeneralTypeIssues]
            return constant
