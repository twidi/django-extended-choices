"""Provides a form field for django to use constants instead of values as available values.

Notes
-----

The documentation format in this file is `numpydoc`_.

.. _numpydoc: https://github.com/numpy/numpy/blob/master/doc/HOWTO_DOCUMENT.rst.txt

"""

from __future__ import annotations

from typing import Any

from django import forms

from .choices import Choices
from .declarative import ChoicesClass, ChoicesClassType


class NamedExtendedChoiceFormField(forms.Field):
    """Field to use with choices where values are constant names instead of choice values.

    Should not be very useful in normal HTML form, but if API validation is done via a form, it
    will to have more readable constants in the API that values
    """
    def __init__(self, choices: Choices | type[ChoicesClass], *args: Any, **kwargs: Any) -> None:
        """Override to ensure that the ``choices`` argument is a ``Choices`` object.

        A choices class (subclass of ``ChoicesClass``) is replaced by its ``as_choices``.
        """

        super().__init__(*args, **kwargs)

        if isinstance(choices, ChoicesClassType):
            choices = choices.as_choices

        # Checked at runtime for code without type checking.
        if not isinstance(choices, Choices):  # pyright: ignore[reportUnnecessaryIsInstance]
            raise ValueError("`choices` must be an instance of `extended_choices.Choices`. Or a subclass of `extended_choices.ChoicesClass`.")

        self.choices = choices

    def to_python(self, value: Any) -> Any:
        """Convert the constant to the real choice value."""

        # ``is_required`` is already checked in ``validate``.
        if value is None:
            return None

        # Validate the type.
        if not isinstance(value, str):
            raise forms.ValidationError(
                "Invalid value type (should be a string).",
                code='invalid-choice-type',
            )

        # Get the constant from the choices object, raising if it doesn't exist.
        try:
            final = getattr(self.choices, value)
        except AttributeError:
            available = '[%s]' % ', '.join(self.choices.constants)
            raise forms.ValidationError(
                "Invalid value (not in available choices. Available ones are: %s" % available,
                code='non-existing-choice',
            )

        return final
