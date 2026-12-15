"""Provides a class syntax to declare choices: ``ChoicesClass`` and ``Choice``.

Example
-------

>>> class STATES(ChoicesClass):
...     ONLINE = Choice(1, 'Online')
...     DRAFT = Choice(2, 'Draft')
>>> STATES.ONLINE
1
>>> STATES.ONLINE.display
'Online'

"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from typing import TYPE_CHECKING, Any, ClassVar, Generic, TypeVar, cast, overload

from .choices import (
    Choices,
    _default_display_transform,  # pyright: ignore[reportPrivateUsage]
    _default_value_transform,  # pyright: ignore[reportPrivateUsage]
    _is_valid_attribute_name,  # pyright: ignore[reportPrivateUsage]
)
from .helpers import ChoiceAttributeMixin, ChoiceEntry

if TYPE_CHECKING:
    from typing_extensions import TypeVar as _TypeVarWithDefault

    T = _TypeVarWithDefault('T', default=str)
else:
    T = TypeVar('T')

__all__ = ['Choice', 'ChoicesClass', 'ChoicesClassType', 'Subset']

# Marks "no value given" in ``Choice`` (``None`` is an invalid value).
_NOT_GIVEN: Any = object()

# Names that break the additional attributes of a choice entry.
_RESERVED_ATTRIBUTE_NAMES = frozenset({
    'constant', 'choice', 'attributes', 'choice_entry', 'original_value', 'creator_type',
})

# Properties of the metaclass: they hide a class attribute with the same name.
_METACLASS_PROPERTIES = ('choices', 'entries', 'constants', 'values', 'displays', 'subsets', 'as_choices')


def _get_internal(owner: object) -> Choices:
    """Return the internal ``Choices`` instance of a choices class.

    Parameters
    ----------
    owner : object
        The choices class that holds the internal ``Choices``.

    Returns
    -------
    Choices
        The internal instance, read in the ``__dict__`` of ``owner`` (never inherited).

    Raises
    ------
    TypeError
        If ``owner`` is not a choices class.
    RuntimeError
        If the internal instance does not exist yet (the class is not ready).

    """
    if not isinstance(owner, ChoicesClassType):
        raise TypeError('%r is not a choices class' % (owner,))
    if '_internal_choices' not in owner.__dict__:
        raise RuntimeError('The choices class %s is not ready' % (owner.__name__,))
    return cast(Choices, owner.__dict__['_internal_choices'])


def _build_entry(
    entry_class: type[ChoiceEntry],
    constant: str,
    value: Any,
    display: Any,
    attributes: Mapping[str, Any] | None,
) -> ChoiceEntry:
    """Build a choice entry, without additional attributes if ``attributes`` is ``None``.

    Raises
    ------
    ValueError
        If an additional attribute cannot be set on the value.
    TypeError
        If the value cannot be subclassed, or if the display is not hashable.

    """
    tuple_: tuple[Any, ...] = (constant, value, display)
    if attributes is not None:
        tuple_ += (attributes,)
    try:
        entry = entry_class(tuple_)
    except AttributeError as exc:
        raise ValueError('Cannot set the additional attributes of "%s": %s' % (constant, exc)) from exc
    hash(entry.display)
    return entry


def _compute_value_and_display(
    cls: type[ChoicesClass],
    choice: Choice[Any],
    constant: str,
) -> tuple[Any, Any]:
    """Return the value and the display of a choice, computed if they were not given.

    Parameters
    ----------
    cls : type[ChoicesClass]
        The class that holds the configuration (``value_transform`` and ``display_transform``).
    choice : Choice
        The declared choice.
    constant : str
        The constant of the choice.

    Returns
    -------
    tuple
        The ``(value, display)`` tuple.

    """
    value = choice.raw_value
    if value is _NOT_GIVEN:
        value = cls.value_transform(constant)
    display = choice.raw_display
    if display is None:
        display = cls.display_transform(constant)
    return value, display


def _resolve_subset_argument(argument: object, cls: type, values: Mapping[str, Any]) -> str:
    """Return the constant named by an argument of a ``Subset``.

    Parameters
    ----------
    argument : object
        The argument: a ``Choice`` of ``cls``, a wrapped constant or value, or a constant name.
    cls : type
        The class that is created.
    values : Mapping
        The value of each constant of the class that is created.

    Returns
    -------
    str
        The name of the constant (not checked against the constants of the class).

    Raises
    ------
    ValueError
        If a ``Choice`` is declared in another class, or if a value does not match.
    TypeError
        If the argument has a wrong type.

    """
    if isinstance(argument, Choice):
        choice: Choice[Any] = argument  # pyright: ignore[reportUnknownVariableType]
        if choice.owner is not cls or choice.constant is None:
            raise ValueError('The choice "%s" is not declared in the class %s' % (choice.constant, cls.__name__))
        return choice.constant
    if isinstance(argument, ChoiceAttributeMixin):
        constant = argument.constant
        if isinstance(argument, str) and argument == constant:
            return constant
        if argument == argument.value:
            if constant not in values or values[constant] != argument:
                raise ValueError('The value %r does not match the constant "%s"' % (argument, constant))
            return constant
        raise TypeError('%r is not a constant, a value or a choice' % (argument,))
    if isinstance(argument, str):
        return argument
    raise TypeError('%r is not a constant, a value or a choice' % (argument,))


def _inherited(bases: tuple[type, ...]) -> tuple[list[ChoiceEntry], dict[str, list[str] | None]]:
    """Return the choice entries and the subsets that a new class copies from its bases.

    The bases that are choices classes are read in the order of ``bases``, in their internal
    ``Choices``.

    Parameters
    ----------
    bases : tuple
        The bases of the class that is created.

    Returns
    -------
    tuple
        The ``(entries, subsets)`` tuple. ``entries`` is the list of the entries of the bases,
        in the order of first occurrence. ``subsets`` gives the list of the constants of each
        subset, by name, in the order of first occurrence. The list is ``None`` if the bases
        do not agree on it (a conflict).

    Raises
    ------
    ValueError
        If the bases do not agree on a constant, or if a name is a constant in one base and a
        subset in another one.

    """
    entries: dict[str, ChoiceEntry] = {}
    subsets: dict[str, list[str] | None] = {}
    for base in bases:
        if not isinstance(base, ChoicesClassType):
            continue
        internal = _get_internal(base)
        for entry in internal.entries:
            constant = str(entry.constant)
            if constant in subsets:
                raise ValueError('"%s" is a constant in one parent class and a subset in another one' % constant)
            if constant in entries:
                known = entries[constant]
                if (known.constant, known.value, known.display, known.attributes) != (
                        entry.constant, entry.value, entry.display, entry.attributes):
                    raise ValueError('"%s" is defined differently in the parent classes' % constant)
                continue
            entries[constant] = entry
        for subset_name in internal.subsets:
            if subset_name in entries:
                raise ValueError('"%s" is a constant in one parent class and a subset in another one' % subset_name)
            subset = cast(Choices, getattr(internal, subset_name))
            constants = [str(entry.constant) for entry in subset.entries]
            if subset_name not in subsets:
                subsets[subset_name] = constants
            elif subsets[subset_name] != constants:
                subsets[subset_name] = None
    return list(entries.values()), subsets


class Choice(Generic[T]):
    """Declare a choice in the body of a choices class.

    The name of the attribute is the constant. On the class, the attribute returns the value.

    Parameters
    ----------
    value : T, optional
        The value of the choice. If not given, it is ``value_transform(constant)``.
        ``None`` is refused.
    display : Any, optional
        The display of the choice. If ``None``, it is ``display_transform(constant)``.
    **attributes : Any
        The additional attributes of the choice entry.

    Attributes
    ----------
    owner : type or None
        The class where the choice is declared (set by ``__set_name__``).
    constant : str or None
        The name of the choice (set by ``__set_name__``).
    raw_value : Any
        The value as given, or a marker if not given.
    raw_display : Any
        The display as given.
    attributes : dict
        The additional attributes.

    Raises
    ------
    ValueError
        If the value is ``None``, or if the name of an additional attribute is not valid.

    """

    owner: type | None
    constant: str | None
    raw_value: Any
    raw_display: Any
    attributes: dict[str, Any]

    @overload
    def __init__(self, value: T, display: Any = None, **attributes: Any) -> None: ...

    @overload
    def __init__(self, *, display: Any = None, **attributes: Any) -> None: ...

    def __init__(self, value: Any = _NOT_GIVEN, display: Any = None, **attributes: Any) -> None:
        if value is None:
            raise ValueError('None is not a valid value for a choice')
        for name in attributes:
            if name in _RESERVED_ATTRIBUTE_NAMES or name.startswith('_') or hasattr(ChoiceEntry, name):
                raise ValueError('"%s" cannot be used as the name of an additional attribute' % name)
        self.owner = None
        self.constant = None
        self.raw_value = value
        self.raw_display = display
        self.attributes = attributes

    def __set_name__(self, owner: type, name: str) -> None:
        """Save the owner and the constant, the first time only. Never raises."""
        if self.owner is None:
            self.owner = owner
            self.constant = name

    def __get__(self, instance: object, owner: Any) -> T:
        """Return the value of the choice, read in the internal ``Choices`` of ``owner``."""
        internal = _get_internal(owner)
        constant = self.constant
        if constant is not None and internal.has_constant(constant):
            return cast(T, getattr(internal, constant))
        raise AttributeError(constant)


class Subset:
    """Declare a subset in the body of a choices class.

    The arguments are ``Choice`` objects of the same body, wrapped constants or values, or
    constant names. The subset keeps the order of the arguments.

    Parameters
    ----------
    *choices : object
        The choices of the subset.

    Attributes
    ----------
    owner : type or None
        The class where the subset is declared (set by ``__set_name__``).
    name : str or None
        The name of the subset (set by ``__set_name__``).
    arguments : tuple
        The arguments as given.

    """

    owner: type | None
    name: str | None
    arguments: tuple[object, ...]

    def __init__(self, *choices: object) -> None:
        self.owner = None
        self.name = None
        self.arguments = choices

    def __set_name__(self, owner: type, name: str) -> None:
        """Save the owner and the name, the first time only. Never raises."""
        if self.owner is None:
            self.owner = owner
            self.name = name

    def __get__(self, instance: object, owner: Any) -> Choices:
        """Return the subset, read in the internal ``Choices`` of ``owner``."""
        internal = _get_internal(owner)
        name = self.name
        if name is not None and name in internal.subsets:
            return cast(Choices, getattr(internal, name))
        raise AttributeError(name)


def _saved_name(descriptor: Choice[Any] | Subset) -> str | None:
    """Return the name saved by ``__set_name__``: the constant of a ``Choice``, the name of a ``Subset``."""
    if isinstance(descriptor, Choice):
        return descriptor.constant
    return descriptor.name


def _reset_owner(descriptor: Choice[Any] | Subset) -> None:
    """Reset the owner and the saved name of a ``Choice`` or a ``Subset``, so it can be used again."""
    descriptor.owner = None
    if isinstance(descriptor, Choice):
        descriptor.constant = None
    else:
        descriptor.name = None


class _ClassNamespace(dict[str, Any]):
    """Namespace of the body of a choices class, returned by ``ChoicesClassType.__prepare__``.

    Parameters
    ----------
    class_name : str
        The name of the class that is created (used in the error messages).

    Raises
    ------
    ValueError
        If a name is assigned a second time and the old or the new value is a ``Choice`` or a
        ``Subset``. Other names can be assigned again (``@typing.overload`` methods, loop
        variables).

    """

    def __init__(self, class_name: str) -> None:
        super().__init__()
        self.class_name = class_name

    def __setitem__(self, key: str, value: Any) -> None:
        if key in self and (isinstance(self[key], (Choice, Subset)) or isinstance(value, (Choice, Subset))):
            raise ValueError('"%s" is assigned twice in the body of %s' % (key, self.class_name))
        super().__setitem__(key, value)


class ChoicesClassType(type):
    """Metaclass of ``ChoicesClass``: validates the body and builds the internal ``Choices`` of each class."""

    @classmethod
    def __prepare__(  # noqa: N804
        mcs,
        name: str,
        bases: tuple[type, ...],
        /,
        **kwargs: Any,
    ) -> _ClassNamespace:
        """Return the namespace of the class body, which refuses some double assignments."""
        return _ClassNamespace(name)

    def __new__(
        mcs,  # noqa: N804
        name: str,
        bases: tuple[type, ...],
        namespace: dict[str, Any],
        /,
        **kwargs: Any,
    ) -> ChoicesClassType:
        """Validate the body, create the class, and build its internal ``Choices``.

        Raises
        ------
        TypeError
            For class keyword arguments, and for some wrong values or ``Subset`` arguments.
        ValueError
            For an invalid name, a reused ``Choice`` or ``Subset`` object, or invalid content.

        """
        # 1. Class keyword arguments: the configuration uses class attributes.
        if kwargs:
            raise TypeError('The choices class %s does not accept class keyword arguments (%s): '
                            'set class attributes instead' % (name, ', '.join(sorted(kwargs))))

        # 2. The Choice and Subset objects of the body, and those without owner yet.
        descriptors: dict[str, Choice[Any] | Subset] = {
            key: item for key, item in namespace.items() if isinstance(item, (Choice, Subset))
        }
        unowned = [descriptor for descriptor in descriptors.values() if descriptor.owner is None]

        # 3. The inherited names: the constants and the subsets copied from the bases.
        inherited_entries, inherited_subsets = _inherited(bases)
        inherited_constants = {str(entry.constant) for entry in inherited_entries}
        for subset_name, constants in inherited_subsets.items():
            if constants is None and not isinstance(descriptors.get(subset_name), Subset):
                raise ValueError('The subset "%s" has different constants in the parent classes of %s: '
                                 'replace it in the body' % (subset_name, name))

        # 4. The names of the body.
        stripped_name = name.lstrip('_')
        # Python mangles "__X" to "_<name without leading underscores>__X" (not when this name is empty).
        mangled_prefix = '_%s__' % stripped_name if stripped_name else '__'
        for key, descriptor in descriptors.items():
            if not _is_valid_attribute_name(key):
                raise ValueError('"%s" in %s is not a valid Python identifier, or is a keyword' % (key, name))
            if key.startswith('__') or key.startswith(mangled_prefix):
                raise ValueError('"%s" in %s starts with two underscores (Python mangles such a name)' % (key, name))
            if key in inherited_constants or (key in inherited_subsets and isinstance(descriptor, Choice)):
                raise ValueError('"%s" in %s is already defined in a parent class' % (key, name))
            if key in inherited_subsets:
                continue  # A ``Subset`` that replaces an inherited subset.
            if any(hasattr(base, key) for base in bases):
                raise ValueError('"%s" in %s is already an attribute of a base class' % (key, name))
        for key in namespace:
            if key in descriptors or (key.startswith('__') and key.endswith('__')):
                continue
            if key in _METACLASS_PROPERTIES:
                raise ValueError('"%s" in %s is a property of the metaclass, it cannot be set' % (key, name))
            if key == '_internal_choices':
                raise ValueError('"%s" in %s is a reserved name' % (key, name))
            if key in inherited_constants or key in inherited_subsets:
                raise ValueError('"%s" in %s is already defined in a parent class' % (key, name))
        names_by_id: dict[int, str] = {}
        for key, descriptor in descriptors.items():
            if id(descriptor) in names_by_id:
                raise ValueError('"%s" and "%s" in %s are the same object' % (names_by_id[id(descriptor)], key, name))
            names_by_id[id(descriptor)] = key

        # 5. The class. On any failure, the objects of the body can be used again.
        try:
            cls = super().__new__(mcs, name, bases, dict(namespace))
            config = cast('type[ChoicesClass]', cls)

            for key, descriptor in descriptors.items():
                if descriptor.owner is not config or _saved_name(descriptor) != key:
                    raise ValueError('"%s" in %s is already used as "%s" in %r'
                                     % (key, name, _saved_name(descriptor), descriptor.owner))

            # The names of the new class: the inherited names first, then the new body names.
            all_names = [str(entry.constant) for entry in inherited_entries]
            all_names += inherited_subsets
            all_names += [key for key in descriptors if key not in inherited_subsets]

            probe = config.choices_class(dict_class=config.dict_class, mutable=False)
            for key in all_names:
                if hasattr(probe, key):
                    raise ValueError('"%s" in %s is an attribute of the choices_class %s'
                                     % (key, name, config.choices_class.__name__))

            # Inherited names hidden by another base: the first class of the MRO with the name
            # must hold a ``Choice`` or a ``Subset``.
            for key in all_names:
                for klass in cls.__mro__:
                    if key in klass.__dict__:
                        if not isinstance(klass.__dict__[key], (Choice, Subset)):
                            raise ValueError('"%s" in %s is hidden by the attribute "%s" of %s'
                                             % (key, name, key, klass.__name__))
                        break

            choices: dict[str, Choice[Any]] = {}
            subsets: dict[str, Subset] = {}
            for key, descriptor in descriptors.items():
                if isinstance(descriptor, Choice):
                    choices[key] = descriptor
                else:
                    subsets[key] = descriptor

            # Values and displays, read with the configuration of the new class.
            values: dict[str, Any] = {
                str(entry.constant): entry.value.original_value for entry in inherited_entries
            }
            displays: dict[str, Any] = {}
            for constant, choice in choices.items():
                values[constant], displays[constant] = _compute_value_and_display(config, choice, constant)

            # Subset arguments (they compare with the computed values).
            subset_constants = {
                subset_name: [_resolve_subset_argument(argument, cls, values) for argument in subset.arguments]
                for subset_name, subset in subsets.items()
            }

            # The copied entries first, rebuilt with the configuration of the new class.
            entries = [
                _build_entry(
                    config.choices_class.ChoiceEntryClass,
                    str(entry.constant),
                    entry.value.original_value,
                    entry.display.original_value,
                    entry.attributes,
                )
                for entry in inherited_entries
            ] + [
                _build_entry(
                    config.choices_class.ChoiceEntryClass,
                    constant,
                    values[constant],
                    displays[constant],
                    choice.attributes or None,
                )
                for constant, choice in choices.items()
            ]

            internal = config.choices_class(*entries, dict_class=config.dict_class, mutable=False)
            type.__setattr__(cls, '_internal_choices', internal)

            # The inherited subsets first (a body subset that replaces one keeps its position),
            # then the new body subsets.
            all_subsets: dict[str, list[str]] = {}
            for subset_name, constants in inherited_subsets.items():
                if subset_name in subset_constants:
                    all_subsets[subset_name] = subset_constants[subset_name]
                elif constants is not None:
                    all_subsets[subset_name] = constants
            all_subsets.update(subset_constants)

            for subset_name, constants in all_subsets.items():
                for constant in constants:
                    if not internal.has_constant(constant):
                        raise ValueError('"%s" in the subset "%s" is not a constant of %s'
                                         % (constant, subset_name, name))
                internal.add_subset(subset_name, constants)
        except BaseException:
            for descriptor in unowned:
                if descriptor.owner is not None:
                    _reset_owner(descriptor)
            raise
        return cls

    def __iter__(cls) -> Iterator[tuple[Any, Any]]:
        """Iterate over the ``(value, display)`` tuples, in the order of declaration."""
        return iter(_get_internal(cls))

    def __len__(cls) -> int:
        """Return the number of choices."""
        return len(_get_internal(cls))

    def __contains__(cls, item: object) -> bool:
        """Tell if ``item`` is a value of the choices (as ``Choices`` does)."""
        return item in _get_internal(cls)

    def __bool__(cls) -> bool:
        """Always ``True``, even for a class without choice."""
        return True

    @overload
    def __getitem__(cls, key: int) -> tuple[Any, Any]: ...

    @overload
    def __getitem__(cls, key: str) -> Any: ...

    def __getitem__(cls, key: int | str) -> Any:
        """Return a ``(value, display)`` tuple by index, or a constant (or subset) by name.

        Raises
        ------
        KeyError
            If the name is not a constant nor a subset.

        """
        internal = _get_internal(cls)
        if isinstance(key, str):
            if internal.has_constant(key) or key in internal.subsets:
                return getattr(internal, key)
            raise KeyError(key)
        return internal[key]

    @property
    def choices(cls) -> tuple[tuple[Any, Any], ...]:
        """The ``(value, display)`` tuples, as expected by Django."""
        return _get_internal(cls).choices

    @property
    def entries(cls) -> list[ChoiceEntry]:
        """The list of choice entries."""
        return _get_internal(cls).entries

    @property
    def constants(cls) -> dict[str, ChoiceEntry]:
        """The entries by constant."""
        return _get_internal(cls).constants

    @property
    def values(cls) -> dict[Any, ChoiceEntry]:
        """The entries by value."""
        return _get_internal(cls).values

    @property
    def displays(cls) -> dict[Any, ChoiceEntry]:
        """The entries by display."""
        return _get_internal(cls).displays

    @property
    def subsets(cls) -> list[str]:
        """The names of the saved subsets."""
        return _get_internal(cls).subsets

    @property
    def as_choices(cls) -> Choices:
        """The internal ``Choices`` instance."""
        return _get_internal(cls)


class ChoicesClass(metaclass=ChoicesClassType):
    """Base class to declare choices with a class.

    Example
    -------

    >>> class STATES(ChoicesClass):
    ...     ONLINE = Choice(1, 'Online')
    >>> STATES.ONLINE.constant
    'ONLINE'

    """

    dict_class: ClassVar[type[dict[Any, Any]]] = dict
    mutable: ClassVar[bool] = True
    choices_class: ClassVar[type[Choices]] = Choices
    display_transform: Callable[[str], Any] = staticmethod(_default_display_transform)
    value_transform: Callable[[str], Any] = staticmethod(_default_value_transform)
    do_not_call_in_templates: ClassVar[bool] = True

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        raise TypeError('%s cannot be instantiated' % type(self).__name__)

    @classmethod
    def for_constant(cls, constant: str) -> ChoiceEntry:
        """Return the entry for a constant. Raise ``KeyError`` if unknown."""
        return _get_internal(cls).for_constant(constant)

    @classmethod
    def for_value(cls, value: Any) -> ChoiceEntry:
        """Return the entry for a value. Raise ``KeyError`` if unknown."""
        return _get_internal(cls).for_value(value)

    @classmethod
    def for_display(cls, display: Any) -> ChoiceEntry:
        """Return the entry for a display. Raise ``KeyError`` if unknown."""
        return _get_internal(cls).for_display(display)

    @classmethod
    def has_constant(cls, constant: str) -> bool:
        """Tell if the constant exists."""
        return _get_internal(cls).has_constant(constant)

    @classmethod
    def has_value(cls, value: Any) -> bool:
        """Tell if the value exists."""
        return _get_internal(cls).has_value(value)

    @classmethod
    def has_display(cls, display: Any) -> bool:
        """Tell if the display exists."""
        return _get_internal(cls).has_display(display)

    @classmethod
    def extract_subset(cls, *constants: str) -> Choices:
        """Return a new ``Choices`` with only the given constants, without saving it as a subset."""
        return _get_internal(cls).extract_subset(*constants)
