"""Provides a class syntax to declare choices: ``ChoicesClass``, ``Choice`` and ``Subset``.

A choices class is a subclass of ``ChoicesClass``. Each ``Choice`` of its body is a choice:
the name of the attribute is the constant. A ``Subset`` is a subset of these choices.

Declaration
-----------

>>> class STATES(ChoicesClass):
...     ONLINE = Choice(1, 'Online')
...     DRAFT = Choice(2, 'Draft')
...     OFFLINE = Choice(3, 'Offline', icon='off')
...     NOT_ONLINE = Subset(DRAFT, OFFLINE)

On the class, a constant is its value. It has the attributes of a choice entry:

>>> STATES.ONLINE
1
>>> STATES.ONLINE.display
'Online'
>>> STATES.ONLINE.constant
'ONLINE'
>>> STATES.OFFLINE.icon
'off'

The class is iterable, as ``Choices``. It gives the ``(value, display)`` tuples:

>>> list(STATES)
[(1, 'Online'), (2, 'Draft'), (3, 'Offline')]
>>> len(STATES)
3
>>> 2 in STATES
True

A subset is a ``Choices`` instance:

>>> list(STATES.NOT_ONLINE)
[(2, 'Draft'), (3, 'Offline')]
>>> STATES.NOT_ONLINE.constants.keys()
dict_keys(['DRAFT', 'OFFLINE'])

Access to the choice entries
----------------------------

>>> STATES.for_value(2).constant
'DRAFT'
>>> STATES.for_constant('ONLINE').display
'Online'
>>> STATES.for_display('Offline').value
3
>>> STATES.has_value(4)
False
>>> STATES['OFFLINE']
3

Automatic values and displays
-----------------------------

Without a value, the value is computed from the constant, as in ``AutoChoices``.
Without a display, the display is computed from the constant, as in ``AutoDisplayChoices``:

>>> class PLANETS(ChoicesClass):
...     EARTH = Choice()
...     GAS_GIANT = Choice(display='Big one')
...     MARS = Choice(3)
>>> list(PLANETS)
[('earth', 'Earth'), ('gas_giant', 'Big one'), (3, 'Mars')]

Configuration
-------------

The configuration uses class attributes: ``dict_class``, ``mutable``, ``choices_class``,
``display_transform`` and ``value_transform``. A transform must be wrapped in ``staticmethod``.

>>> from collections import OrderedDict
>>> class COLORS(ChoicesClass):
...     dict_class = OrderedDict
...     value_transform = staticmethod(str.upper)
...     RED = Choice()
>>> COLORS.RED
'RED'
>>> type(COLORS.constants).__name__
'OrderedDict'

Inheritance
-----------

A subclass copies the choices and the subsets of its parents. Then it adds its own:

>>> class MORE_STATES(STATES):
...     ARCHIVED = Choice(4, 'Archived')
...     NOT_DRAFT = Subset(STATES.ONLINE, STATES.OFFLINE, ARCHIVED)
>>> list(MORE_STATES.NOT_ONLINE)
[(2, 'Draft'), (3, 'Offline')]
>>> list(MORE_STATES.NOT_DRAFT)
[(1, 'Online'), (3, 'Offline'), (4, 'Archived')]
>>> MORE_STATES.ONLINE == STATES.ONLINE
True
>>> STATES.has_constant('ARCHIVED')
False

Adding choices after the declaration
------------------------------------

>>> STATES.add_choices('OLD', ARCHIVED=Choice(4, 'Archived'))
>>> STATES.ARCHIVED
4
>>> list(STATES.OLD)
[(4, 'Archived')]
>>> STATES.add_subset('PUBLIC', ['ONLINE', 'ARCHIVED'])
>>> list(STATES.PUBLIC)
[(1, 'Online'), (4, 'Archived')]

Errors
------

The checks run when the class is created:

>>> class BAD(ChoicesClass):  # doctest: +IGNORE_EXCEPTION_DETAIL
...     ONE = Choice(1)
...     UN = Choice(1)
Traceback (most recent call last):
...
ValueError: You cannot declare two choices with the same value

"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping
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


def _resolve_subset_argument(argument: object, cls: type, subset_name: str, values: Mapping[str, Any]) -> str:
    """Return the constant named by an argument of a ``Subset``.

    Parameters
    ----------
    argument : object
        The argument: a ``Choice`` of ``cls``, a wrapped constant or value, or a constant name.
    cls : type
        The class that is created.
    subset_name : str
        The name of the subset (used in the error messages).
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
        if choice.constant is None:
            raise ValueError('In the subset "%s" of %s: a Choice is not declared in this class'
                             % (subset_name, cls.__name__))
        if choice.owner is not cls:
            raise ValueError('In the subset "%s" of %s: the choice "%s" is not declared in this class'
                             % (subset_name, cls.__name__, choice.constant))
        return choice.constant
    if isinstance(argument, ChoiceAttributeMixin):
        constant = argument.constant
        if isinstance(argument, str) and argument == constant:
            return constant
        if argument == argument.value:
            if constant not in values or values[constant] != argument:
                raise ValueError('In the subset "%s" of %s: the value %r does not match the constant "%s"'
                                 % (subset_name, cls.__name__, argument, constant))
            return constant
        raise TypeError('In the subset "%s" of %s: %r is not a constant, a value or a choice'
                        % (subset_name, cls.__name__, argument))
    if isinstance(argument, str):
        return argument
    raise TypeError('In the subset "%s" of %s: %r is not a constant, a value or a choice'
                    % (subset_name, cls.__name__, argument))


def _inherited(name: str, bases: tuple[type, ...]) -> tuple[list[ChoiceEntry], dict[str, list[str] | None]]:
    """Return the choice entries and the subsets that a new class copies from its bases.

    The bases that are choices classes are read in the order of ``bases``, in their internal
    ``Choices``.

    Parameters
    ----------
    name : str
        The name of the class that is created (used in the error messages).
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
    owners: dict[str, str] = {}
    subset_owners: dict[str, str] = {}
    for base in bases:
        if not isinstance(base, ChoicesClassType):
            continue
        internal = _get_internal(base)
        for entry in internal.entries:
            constant = str(entry.constant)
            if constant in subsets:
                raise ValueError('"%s" is a subset in the parent class %s and a constant in the parent class %s (class %s)'
                                 % (constant, subset_owners[constant], base.__name__, name))
            if constant in entries:
                known = entries[constant]
                if (known.constant, known.value, known.display, known.attributes) != (
                        entry.constant, entry.value, entry.display, entry.attributes):
                    raise ValueError('"%s" in %s is defined differently in the parent classes (%s and %s)'
                                     % (constant, name, owners[constant], base.__name__))
                continue
            entries[constant] = entry
            owners[constant] = base.__name__
        for subset_name in internal.subsets:
            if subset_name in entries:
                raise ValueError('"%s" is a constant in the parent class %s and a subset in the parent class %s (class %s)'
                                 % (subset_name, owners[subset_name], base.__name__, name))
            subset = cast(Choices, getattr(internal, subset_name))
            constants = [str(entry.constant) for entry in subset.entries]
            if subset_name not in subsets:
                subsets[subset_name] = constants
            elif subsets[subset_name] != constants:
                subsets[subset_name] = None
            subset_owners.setdefault(subset_name, base.__name__)
    return list(entries.values()), subsets


def _continue_lookup(descriptor: Choice[Any] | Subset, owner: type, name: str) -> Any:
    """Continue the lookup of ``name`` in the MRO of ``owner``, after the owner of ``descriptor``.

    A descriptor that raises ``AttributeError`` stops the lookup: Python does not go on to the
    next class of the MRO. So, on a miss, the descriptor calls this function to do it.

    Parameters
    ----------
    descriptor : Choice or Subset
        The descriptor that misses.
    owner : type
        The class used for the access.
    name : str
        The name of the attribute.

    Returns
    -------
    Any
        The object found in the first class with the name in its ``__dict__``, after the
        owner of ``descriptor``: the result of its ``__get__`` if it is a descriptor, else the
        object itself.

    Raises
    ------
    AttributeError
        If no class has the name.

    """
    mro = owner.__mro__
    if descriptor.owner in mro:
        for klass in mro[mro.index(descriptor.owner) + 1:]:
            if name in klass.__dict__:
                obj: object = klass.__dict__[name]
                getter = getattr(type(obj), '__get__', None)
                if getter is not None:
                    return getter(obj, None, owner)
                return obj
    raise AttributeError(name)


class Choice(Generic[T]):
    """Declare a choice in the body of a choices class.

    The name of the attribute is the constant. On the class, the attribute returns the value.

    The attributes ``owner``, ``constant`` (set by ``__set_name__``), ``raw_value``,
    ``raw_display`` and ``attributes`` keep the arguments as given.

    Parameters
    ----------
    value : T, optional
        The value of the choice. If not given, it is ``value_transform(constant)``.
        ``None`` is refused.
    display : Any, optional
        The display of the choice. If ``None``, it is ``display_transform(constant)``.
    **attributes : Any
        The additional attributes of the choice entry.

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
        """Return the value of the choice, read in the internal ``Choices`` of ``owner``.

        On a miss, continue the lookup in the MRO of ``owner`` (see ``_continue_lookup``).
        """
        internal = _get_internal(owner)
        constant = self.constant
        if constant is None:
            raise AttributeError(constant)
        if internal.has_constant(constant):
            return cast(T, getattr(internal, constant))
        return cast(T, _continue_lookup(self, owner, constant))


class Subset:
    """Declare a subset in the body of a choices class.

    The arguments are ``Choice`` objects of the same body, wrapped constants or values, or
    constant names. The subset keeps the order of the arguments.

    Parameters
    ----------
    *choices : object
        The choices of the subset.

    The attributes ``owner`` and ``name`` are set by ``__set_name__``. ``arguments`` keeps the
    arguments as given.

    Raises
    ------
    TypeError
        When the class is created, if an argument has a wrong type (for example a display).
    ValueError
        When the class is created, if an argument is a ``Choice`` of another class, if a
        constant does not exist in the class, or if a value does not match its constant.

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
        """Return the subset, read in the internal ``Choices`` of ``owner``.

        On a miss, continue the lookup in the MRO of ``owner`` (see ``_continue_lookup``).
        """
        internal = _get_internal(owner)
        name = self.name
        if name is None:
            raise AttributeError(name)
        if name in internal.subsets:
            return cast(Choices, getattr(internal, name))
        return cast(Choices, _continue_lookup(self, owner, name))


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
        inherited_entries, inherited_subsets = _inherited(name, bases)
        inherited_constants = {str(entry.constant) for entry in inherited_entries}
        for subset_name, constants in inherited_subsets.items():
            if constants is None and subset_name not in namespace:
                raise ValueError('The subset "%s" has different constants in the parent classes of %s: '
                                 'replace it with a `Subset` in the body' % (subset_name, name))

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
                subset_name: [_resolve_subset_argument(argument, cls, subset_name, values) for argument in subset.arguments]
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

            try:
                internal = config.choices_class(*entries, dict_class=config.dict_class, mutable=False)
            except ValueError as error:
                raise ValueError('In the choices class "%s": %s' % (name, error)) from error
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

    The choices and the subsets of the parents are copied at the creation of a subclass.
    A choices class cannot be instantiated.

    Configuration, as class attributes:

    - ``dict_class``: the class of the dicts of the internal ``Choices`` (``dict`` by default).
    - ``mutable``: if ``False``, ``add_choices`` raises ``RuntimeError`` (``True`` by default).
    - ``choices_class``: the ``Choices`` class of the internal instance (``Choices`` by default).
    - ``display_transform``: gives the display from the constant, if a ``Choice`` has no display.
      Wrap it in ``staticmethod``.
    - ``value_transform``: gives the value from the constant, if a ``Choice`` has no value.
      Wrap it in ``staticmethod``.
    - ``do_not_call_in_templates``: ``True``, so Django templates do not call the class.

    Raises
    ------
    TypeError
        At the creation of a class, if a class keyword argument is given, if a value cannot be
        subclassed (for example a ``bool``), or if a display is not hashable.
    ValueError
        At the creation of a class, if a name is not valid or is already used, if a constant or
        a value is declared twice, or if a ``Choice`` or a ``Subset`` is reused.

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

    @classmethod
    def add_choices(cls, subset_name: str | None = None, /, **choices: Choice[Any]) -> None:
        """Add choices to the class, and optionally a subset with only these choices.

        All the checks run before any change: if one fails, the class does not change.

        Parameters
        ----------
        subset_name : str, optional
            The name of a new subset with the new choices (positional only, so no constant
            name is reserved).
        **choices : Choice
            The new choices, by constant. The value and the display are computed with the
            current configuration of the class.

        Raises
        ------
        TypeError
            If the class is ``ChoicesClass`` itself, if a choice is not a ``Choice``, if a value
            cannot be subclassed, or if a display is not hashable.
        RuntimeError
            If ``mutable`` is ``False`` on the class.
        ValueError
            If a name is not valid or is already used, if the same ``Choice`` is given twice or
            already has an owner, if a value already exists, or if an additional attribute
            cannot be set.

        Example
        -------

        >>> class STATES(ChoicesClass):
        ...     ONLINE = Choice(1, 'Online')
        >>> STATES.add_choices('OLD', ARCHIVED=Choice(4, 'Archived'))
        >>> STATES.ARCHIVED
        4
        >>> list(STATES.OLD)
        [(4, 'Archived')]

        """
        # 1. The base class: a change would change every later subclass.
        if cls is ChoicesClass:
            raise TypeError('add_choices cannot be called on ChoicesClass itself')
        # 2. The configuration, read at each call.
        if not cls.mutable:
            raise RuntimeError('The choices class %s is not mutable' % cls.__name__)
        # 3. Only ``Choice`` objects.
        for constant, choice in choices.items():
            if not isinstance(choice, Choice):  # pyright: ignore[reportUnnecessaryIsInstance]
                raise TypeError('"%s" must be a Choice, not %r' % (constant, choice))
        internal = _get_internal(cls)
        names = list(choices)
        if subset_name is not None:
            names.append(subset_name)
        # 4. Valid names.
        for name in names:
            if not _is_valid_attribute_name(name):
                raise ValueError('"%s" is not a valid Python identifier, or is a keyword' % (name,))
            if name.startswith('__'):
                raise ValueError('"%s" starts with two underscores' % name)
        # 5. Names already used on the class.
        for name in names:
            if hasattr(cls, name):
                raise ValueError('"%s" is already an attribute of %s' % (name, cls.__name__))
        # 6. Names already used on the internal ``Choices``.
        for name in names:
            if hasattr(internal, name):
                raise ValueError('"%s" is an attribute of the internal choices of %s' % (name, cls.__name__))
        # 7. A subset name that is also a new constant.
        if subset_name is not None and subset_name in choices:
            raise ValueError('"%s" cannot be the subset name and a constant' % subset_name)
        # 8. The same ``Choice`` object given twice.
        names_by_id: dict[int, str] = {}
        for constant, choice in choices.items():
            if id(choice) in names_by_id:
                raise ValueError('"%s" and "%s" are the same object' % (names_by_id[id(choice)], constant))
            names_by_id[id(choice)] = constant
        # 9. A ``Choice`` already used in a class.
        for constant, choice in choices.items():
            if choice.owner is not None:
                raise ValueError('"%s" is already used as "%s" in %r' % (constant, choice.constant, choice.owner))

        # The entries, built with the current configuration. Nothing is changed yet.
        entries: list[ChoiceEntry] = []
        for constant, choice in choices.items():
            value, display = _compute_value_and_display(cls, choice, constant)
            entries.append(_build_entry(
                internal.ChoiceEntryClass, constant, value, display, choice.attributes or None,
            ))

        # The internal ``Choices`` checks the values before it adds anything.
        internal._mutable = True  # pyright: ignore[reportPrivateUsage]
        try:
            internal.add_choices(*entries, name=subset_name)
        except ValueError as error:
            raise ValueError('In the choices class "%s": %s' % (cls.__name__, error)) from error
        finally:
            internal._mutable = False  # pyright: ignore[reportPrivateUsage]

        # The descriptors: ``setattr`` does not call ``__set_name__``.
        for constant, choice in choices.items():
            choice.owner = cls
            choice.constant = constant
            type.__setattr__(cls, constant, choice)
        if subset_name is not None:
            subset = Subset()
            subset.owner = cls
            subset.name = subset_name
            type.__setattr__(cls, subset_name, subset)

    @classmethod
    def add_subset(cls, name: str, constants: Iterable[str]) -> None:
        """Add a subset with the given constants. It works also if ``mutable`` is ``False``.

        Parameters
        ----------
        name : str
            The name of the subset.
        constants : Iterable[str]
            The constants of the subset, in this order.

        Raises
        ------
        TypeError
            If the class is ``ChoicesClass`` itself.
        ValueError
            If the name is not valid or is already used, or if a constant does not exist.

        """
        if cls is ChoicesClass:
            raise TypeError('add_subset cannot be called on ChoicesClass itself')
        internal = _get_internal(cls)
        if not _is_valid_attribute_name(name):
            raise ValueError('"%s" is not a valid Python identifier, or is a keyword' % (name,))
        if name.startswith('__'):
            raise ValueError('"%s" starts with two underscores' % name)
        if hasattr(cls, name):
            raise ValueError('"%s" is already an attribute of %s' % (name, cls.__name__))
        if hasattr(internal, name):
            raise ValueError('"%s" is an attribute of the internal choices of %s' % (name, cls.__name__))
        internal.add_subset(name, constants)
        subset = Subset()
        subset.owner = cls
        subset.name = name
        type.__setattr__(cls, name, subset)
