|PyPI Version| |Python Versions| |Django Versions| |Build Status| |Doc Status|

django-extended-choices
=======================

A little application to improve Django choices
----------------------------------------------

``django-extended-choices`` aims to provide a better and more readable
way of using choices_ in Django_.

Installation
------------

You can install directly via pip (since version ``0.3``)::

    $ pip install django-extended-choices

Or from the Github_ repository (``master`` branch by default)::

    $ git clone https://github.com/twidi/django-extended-choices.git
    $ cd django-extended-choices
    $ pip install .

Usage
-----

The aim is to replace this:

.. code-block:: python

    STATE_ONLINE  = 1
    STATE_DRAFT   = 2
    STATE_OFFLINE = 3

    STATE_CHOICES = (
        (STATE_ONLINE,  'Online'),
        (STATE_DRAFT,   'Draft'),
        (STATE_OFFLINE, 'Offline'),
    )

    STATE_DICT = dict(STATE_CHOICES)

    class Content(models.Model):
        title      = models.CharField(max_length=255)
        content    = models.TextField()
        state      = models.PositiveSmallIntegerField(choices=STATE_CHOICES, default=STATE_DRAFT)

        def __unicode__(self):
            return u'Content "%s" (state=%s)' % (self.title, STATE_DICT[self.state])

    print(Content.objects.filter(state=STATE_ONLINE))

by this:

.. code-block:: python

    from extended_choices import Choices

    STATES = Choices(
        ('ONLINE',  1, 'Online'),
        ('DRAFT',   2, 'Draft'),
        ('OFFLINE', 3, 'Offline'),
    )

    class Content(models.Model):
        title      = models.CharField(max_length=255)
        content    = models.TextField()
        state      = models.PositiveSmallIntegerField(choices=STATES, default=STATES.DRAFT)

        def __unicode__(self):
            return u'Content "%s" (state=%s)' % (self.title, STATES.for_value(self.state).display)

    print(Content.objects.filter(state=STATES.ONLINE))


As you can see there is only one declaration for all states with, for each state, in order:

* the pseudo-constant name which can be used (``STATES.ONLINE`` replaces the previous ``STATE_ONLINE``)
* the value to use in the database - which could equally be a string
* the name to be displayed - and you can wrap the text in ``ugettext_lazy()`` if you need i18n

And then, you can use:

* ``STATES``, or ``STATES.choices``, to use with ``choices=`` in fields declarations
* ``STATES.for_constant(constant)``, to get the choice entry from the constant name
* ``STATES.for_value(constant)``, to get the choice entry from the key used in database
* ``STATES.for_display(constant)``, to get the choice entry from the displayable value (can be useful in some case)

Each choice entry obtained by ``for_constant``, ``for_value`` and ``for_display`` return a tuple as
given to the ``Choices`` constructor, but with additional attributes:

.. code-block:: python

    >>> entry = STATES.for_constant('ONLINE')
    >>> entry == ('ONLINE', 1, 'Online')
    True
    >>> entry.constant
    'ONLINE'
    >>> entry.value
    1
    >>> entry.display
    'Online'

These attributes are chainable (with a weird example to see chainability):

.. code-block:: python

    >>> entry.constant.value
    1
    >>> entry.constant.value.value.display.constant.display
    'Online'

To allow this, we had to remove support for ``None`` values. Use empty strings instead.

Note that constants can be accessed via a dict key (``STATES['ONLINE']`` for example) if
you want to fight your IDE that may warn you about undefined attributes.


You can check whether a value is in a ``Choices`` object directly:

.. code-block:: python

    >>> 1 in STATES
    True
    >>> 42 in STATES
    False


You can even iterate on a ``Choices`` objects to get choices as seen by Django:

.. code-block:: python

    >>> for choice in STATES:
    ...     print(choice)
    (1, 'Online')
    (2, 'Draft')
    (3, 'Offline')

To get all choice entries as given to the ``Choices`` object, you can use the ``entries``
attribute:

.. code-block:: python

    >>> for choice_entry in STATES.entries:
    ...     print(choice_entry)
    ('ONLINE',  1, 'Online'),
    ('DRAFT',   2, 'Draft'),
    ('OFFLINE', 3, 'Offline'),

Or the following dicts, using constants, values or display names, as keys, and the matching
choice entry as values:

* ``STATES.constants``
* ``STATES.values``
* ``STATES.displays``


.. code-block:: python

    >>> STATES.constants['ONLINE'] is STATES.for_constant('ONLINE')
    True
    >>> STATES.values[2] is STATES.for_value(2)
    True
    >>> STATES.displays['Offline'] is STATES.for_display('Offline')
    True


If you want these dicts to be ordered, you can pass the dict class to use to the
``Choices`` constructor:

.. code-block:: python

    from collections import OrderedDict
    STATES = Choices(
        ('ONLINE',  1, 'Online'),
        ('DRAFT',   2, 'Draft'),
        ('OFFLINE', 3, 'Offline'),
        dict_class = OrderedDict
    )

Since version ``1.1``, the new ``OrderedChoices`` class is provided, that is exactly that:
a ``Choices`` using ``OrderedDict`` by default for ``dict_class``. You can directly import
it from ``extended_choices``.

You can check if a constant, value, or display name exists:

.. code-block:: python

    >>> STATES.has_constant('ONLINE')
    True
    >>> STATES.has_value(1)
    True
    >>> STATES.has_display('Online')
    True

You can create subsets of choices within the same ``Choices`` instance:

.. code-block:: python

    >>> STATES.add_subset('NOT_ONLINE', ('DRAFT', 'OFFLINE',))
    >>> STATES.NOT_ONLINE
    (2, 'Draft')
    (3, 'Offline')

Now, ``STATES.NOT_ONLINE`` is a real ``Choices`` instance, with a subset of the main ``STATES``
constants.

You can use it to generate choices for when you only want a subset of choices available:

.. code-block:: python

    offline_state = models.PositiveSmallIntegerField(
        choices=STATES.NOT_ONLINE,
        default=STATES.DRAFT
    )

As the subset is a real ``Choices`` instance, you have the same attributes and methods:

.. code-block:: python

    >>> STATES.NOT_ONLINE.for_constant('OFFLINE').value
    3
    >>> STATES.NOT_ONLINE.for_value(1).constant
    Traceback (most recent call last):
    ...
    KeyError: 3
    >>> list(STATES.NOT_ONLINE.constants.keys())
    ['DRAFT', 'OFFLINE']
    >>> STATES.NOT_ONLINE.has_display('Online')
    False

You can create as many subsets as you want, reusing the same constants if needed:

.. code-block:: python

    STATES.add_subset('NOT_OFFLINE', ('ONLINE', 'DRAFT'))

If you want to check membership in a subset you could do:

.. code-block:: python

    def is_online(self):
        # it's an example, we could have just tested with STATES.ONLINE
        return self.state not in STATES.NOT_ONLINE


If you want to filter a queryset on values from a subset, you can use ``values``, but as ``values`` is a dict, ``keys()`` must be user:

.. code-block:: python

    Content.objects.filter(state__in=STATES.NOT_ONLINE.values.keys())

You can add choice entries in many steps using ``add_choices``, possibly creating subsets at
the same time.

To construct the same ``Choices`` as before, we could have done:

.. code-block:: python

    STATES = Choices()
    STATES.add_choices(
        ('ONLINE', 1, 'Online')
    )
    STATES.add_choices(
        ('DRAFT',   2, 'Draft'),
        ('OFFLINE', 3, 'Offline'),
        name='NOT_ONLINE'
    )

You can also pass the ``argument`` to the ``Choices`` constructor to create a subset with all
the choices entries added at the same time (it will call ``add_choices`` with the name and the
entries)

The list of existing subset names is in the ``subsets`` attributes of the parent ``Choices``
object.

If you want a subset of the choices but not save it in the original ``Choices`` object, you can
use ``extract_subset`` instead of ``add_subset``

.. code-block:: python

    >>> subset = STATES.extract_subset('DRAFT', 'OFFLINE')
    >>> subset
    (2, 'Draft')
    (3, 'Offline')


As for a subset created by ``add_subset``, you have a real ``Choices`` object, but not accessible
from the original ``Choices`` object.

Note that in ``extract_subset``, you pass the strings directly, not in a list/tuple as for the
second argument of ``add_subset``.

Additional attributes
---------------------

Each tuple must contain three elements. But you can pass a dict as a fourth one and each entry of this dict will be saved as an attribute
of the choice entry

.. code-block:: python

    >>> PLANETS = Choices(
    ...     ('EARTH', 'earth', 'Earth', {'color': 'blue'}),
    ...     ('MARS', 'mars', 'Mars', {'color': 'red'}),
    ... )
    >>> PLANETS.EARTH.color
    'blue'


Auto display/value
------------------

We provide two classes to eases the writing of your choices, attended you don't need translation on the display value.

AutoChoices
'''''''''''

It's the simpler and faster version: you just past constants and:

- the value saved in database will be constant lower cased
- the display value will be the constant with ``_`` replaced by spaces, and the first letter capitalized

.. code-block:: python

    >>> from extended_choices import AutoChoices
    >>> PLANETS = AutoChoices('EARTH', 'MARS')
    >>> PLANETS.EARTH.value
    'earth'
    >>> PLANETS.MARS.display
    'Mars'

If you want to pass additional attributes, pass a tuple with the dict as a last element:


.. code-block:: python

    >>> PLANETS = AutoChoices(
    ...     ('EARTH', {'color': 'blue'}),
    ...     ('MARS', {'color': 'red'}),
    ... )
    >>> PLANETS.EARTH.value
    'earth'
    >>> PLANETS.EARTH.color
    'blue'


You can change the transform function used to convert the constant to the value to be saved and the display value, by passing
``value_transform`` and ``display_transform`` functions to the constructor.

.. code-block:: python

    >>> PLANETS = AutoChoices(
    ...     'EARTH', 'MARS',
    ...     value_transform=lambda const: 'planet_' + const.lower().
    ...     display_transform=lambda const: 'Planet: ' + const.lower().
    ... )
    >>> PLANETS.EARTH.value
    'planet_earth'
    >>> PLANETS.MARS.display
    'Planet: mars'


If you find yourself repeting these transform functions you can have a base class that defines these function, as class attributes:

.. code-block:: python

    >>> class MyAutoChoices(AutoChoices):
    ...     value_transform=staticmethod(lambda const: const.upper())
    ...     display_transform=staticmethod(lambda const: const.lower())

    >>> PLANETS = MyAutoChoices('EARTH', 'MARS')
    >>> PLANETS.EARTH.value
    'EARTH'
    >>> PLANETS.MARS.dispay
    'mars'

Of course you can still override the functions by passing them to the constructor.

If you want, for an entry, force a specific value, you can do it by simply passing it as a second argument:

.. code-block:: python

    >>> PLANETS = AutoChoices(
    ...     'EARTH',
    ...     ('MARS', 'red-planet'),
    ... )
    >>> PLANETS.MARS.value
    'red-planet'

And then if you want to set the display, pass a third one:

.. code-block:: python

    >>> PLANETS = AutoChoices(
    ...     'EARTH',
    ...     ('MARS', 'red-planet', 'Red planet'),
    ... )
    >>> PLANETS.MARS.value
    'red-planet'
    >>> PLANETS.MARS.display
    'Red planet'


To force a display value but let the db value to be automatically computed, use ``None`` for the second argument:

.. code-block:: python

    >>> PLANETS = AutoChoices(
    ...     'EARTH',
    ...     ('MARS', None, 'Red planet'),
    ... )
    >>> PLANETS.MARS.value
    'mars'
    >>> PLANETS.MARS.display
    'Red planet'


AutoDisplayChoices
''''''''''''''''''

In this version, you have to define the value to save in database. The display value will be composed like in ``AutoChoices``

.. code-block:: python

    >>> from extended_choices import AutoDisplayChoices
    >>> PLANETS = AutoDisplayChoices(
    ...     ('EARTH', 1),
    ...     ('MARS', 2),
    ... )
    >>> PLANETS.EARTH.value
    1
    >>> PLANETS.MARS.display
    'Mars'

If you want to pass additional attributes, pass a tuple with the dict as a last element:


.. code-block:: python

    >>> PLANETS = AutoDisplayChoices(
    ...     ('EARTH', 'earth', {'color': 'blue'}),
    ...     ('MARS', 'mars', {'color': 'red'}),
    ... )
    >>> PLANETS.EARTH.value
    1
    >>> PLANETS.EARTH.display
    'Earth'
    >>> PLANETS.EARTH.color
    'blue'


As in ``AutoChoices``, you can change the transform function for the value to display by passing ``display_transform`` to the
constructor.

If you want, for an entry, force a specific display, you can do it by simply passing it as a third argument:

.. code-block:: python

    >>> PLANETS = AutoChoices(
    ...     ('EARTH', 1),
    ...     ('MARS', 2, 'Red planet'),
    ... )
    >>> PLANETS.MARS.display
    'Red planet'

Declare choices with a class
----------------------------

You can declare choices with a class instead of tuples. The attribute name is the constant:

.. code-block:: python

    from extended_choices import ChoicesClass, Choice, Subset

    class STATES(ChoicesClass):
        ONLINE = Choice(1, 'Online')
        DRAFT = Choice(2, _('Draft'))
        OFFLINE = Choice(3, 'Offline', icon='off')
        NOT_ONLINE = Subset(DRAFT, OFFLINE)

    class Content(models.Model):
        title      = models.CharField(max_length=255)
        state      = models.PositiveSmallIntegerField(choices=STATES, default=STATES.DRAFT)

On the class, a constant is its value, with the same attributes as with ``Choices``:

.. code-block:: python

    >>> STATES.ONLINE
    1
    >>> STATES.ONLINE.display
    'Online'
    >>> STATES.OFFLINE.icon
    'off'
    >>> STATES.for_value(2).constant
    'DRAFT'
    >>> list(STATES.NOT_ONLINE)
    [(2, 'Draft'), (3, 'Offline')]

Type checkers know that ``STATES.ONLINE`` is an ``int`` (with ``Choices``, it is ``Any``).
See `Known limits`_ below.

``Choice(value, display, **attributes)``:

* ``value`` is optional. Without it, the value is computed from the constant, as in ``AutoChoices``.
  An explicit ``None`` raises a ``ValueError``: omit the value instead.
* ``display`` is optional. Without it (or with ``None``), the display is computed from the constant,
  as in ``AutoDisplayChoices``.
* The other keyword arguments are the additional attributes of the entry. A name that is used by the
  entry (``constant``, ``choice``, ``attributes``, ``choice_entry``, ``original_value``,
  ``creator_type``, a name that starts with ``_``, or a method of ``tuple`` such as ``count``)
  raises a ``ValueError``.

``Subset(*choices)`` takes the ``Choice`` objects of the same body, or the constant names as strings.

The class is checked when it is created. For example, it raises a ``ValueError`` for a constant or a
value that is used twice, and for a name that is already an attribute of the class (``values``,
``for_value``, ``mutable``...).

Configuration
'''''''''''''

Set these attributes in the body of the class. Subclasses inherit them.

+-----------------------+-----------------------------------------------+---------------------------------------------+
| Attribute             | Default                                       | Equivalent with ``Choices``                 |
+=======================+===============================================+=============================================+
| ``dict_class``        | ``dict``                                      | ``Choices(..., dict_class=...)``,           |
|                       |                                               | ``OrderedChoices``                          |
+-----------------------+-----------------------------------------------+---------------------------------------------+
| ``display_transform`` | ``'CHAOTIC_GOOD'`` gives ``'Chaotic good'``   | ``AutoDisplayChoices(display_transform=)``  |
+-----------------------+-----------------------------------------------+---------------------------------------------+
| ``value_transform``   | ``'CHAOTIC_GOOD'`` gives ``'chaotic_good'``   | ``AutoChoices(value_transform=...)``        |
+-----------------------+-----------------------------------------------+---------------------------------------------+
| ``mutable``           | ``True``                                      | ``Choices(..., mutable=...)``               |
+-----------------------+-----------------------------------------------+---------------------------------------------+
| ``choices_class``     | ``Choices``                                   | a subclass of ``Choices``, for example with |
|                       |                                               | another ``ChoiceEntryClass``                |
+-----------------------+-----------------------------------------------+---------------------------------------------+

Wrap a transform function in ``staticmethod``. Use a ``def`` function, not a ``lambda``
(pyright reports a ``lambda``):

.. code-block:: python

    from collections import OrderedDict

    def upper(constant):
        return constant.upper()

    class COLORS(ChoicesClass):
        dict_class = OrderedDict
        value_transform = staticmethod(upper)

        RED = Choice()  # the value is 'RED', the display is 'Red'
        GREEN = Choice(display='Green!')

* ``choices_class = OrderedChoices`` alone does not give an ``OrderedDict``: set ``dict_class`` too.
* The class calls ``choices_class`` with entries that are already complete. So the transforms of an
  ``AutoChoices`` used as ``choices_class`` have no effect.
* ``dict_class`` and ``choices_class`` are read when the class is created. ``mutable`` is read at each
  ``add_choices``. The transforms are read at the creation, and at each ``add_choices``.
* ``mutable`` only protects ``add_choices``. The internal instance is never mutable (see
  `Edge cases`_).

Subsets
'''''''

A ``Subset`` is a ``Choices`` instance that is not mutable. The arguments of ``Subset`` are read in this
order:

#. a ``Choice`` object of the same body;
#. a constant or a value of an entry, for example ``Parent.ONLINE`` or ``Parent.ONLINE.constant``
   (a display raises a ``TypeError``);
#. a string: a constant name, for example the name of an inherited choice.

The subset keeps the order of the arguments. A constant must exist in the class
(``ValueError`` otherwise).

Inheritance
'''''''''''

A subclass copies the choices and the subsets of its parents, as they are when the subclass is
created. Then it adds the choices and the subsets of its own body:

.. code-block:: python

    class MORE_STATES(STATES):
        ARCHIVED = Choice(4, 'Archived')
        NOT_ONLINE = Subset('DRAFT', 'OFFLINE', ARCHIVED)

    >>> MORE_STATES.ONLINE == STATES.ONLINE
    True
    >>> MORE_STATES.for_constant('ONLINE') is STATES.for_constant('ONLINE')
    False
    >>> MORE_STATES.has_constant('ARCHIVED'), STATES.has_constant('ARCHIVED')
    (True, False)

* The order is: the choices of the first parent, then the new choices of the next parents, then the
  choices of the body.
* The copy keeps the value and the display computed in the parent. The transforms of the subclass
  apply only to the choices of its body.
* A later change of a parent (``add_choices``) is not copied.
* With several parents, a constant that comes from many parents is taken once if it is the same
  in all of them. Otherwise it is a ``ValueError``.
* A ``Choice`` or a ``Subset`` in the body cannot use the name of an inherited constant or of an
  inherited subset, except that a ``Subset`` can replace an inherited subset.
* ``mutable = False`` in a parent does not stop a subclass from declaring choices in its body.
  The subclass inherits ``mutable = False``, so its ``add_choices`` raises.
* A class without any choice is valid. It can be a base class that holds a configuration.

Add choices and subsets after the declaration
'''''''''''''''''''''''''''''''''''''''''''''

.. code-block:: python

    >>> STATES.add_choices('OLD', ARCHIVED=Choice(4, 'Archived'))
    >>> STATES.ARCHIVED
    4
    >>> list(STATES.OLD)
    [(4, 'Archived')]
    >>> STATES.add_subset('PUBLIC', ['ONLINE', 'ARCHIVED'])

* ``add_choices(subset_name=None, /, **choices)``: the values are ``Choice`` objects (not tuples).
  The subset name is positional only, so a constant can have any valid name.
  All the checks run before any change.
* ``add_choices`` raises ``TypeError`` on ``ChoicesClass`` itself, and ``RuntimeError`` if ``mutable``
  is ``False``.
* ``add_subset(name, constants)`` works also if ``mutable`` is ``False``, as with ``Choices``.
* For data computed at run time (``Choices(*generated_tuples)``), create an empty class, then call
  ``add_choices(**{constant: Choice(value, display) for ...})``.

Difference with ``Choices``
'''''''''''''''''''''''''''

A choices class is a class, not a list. Everything of ``Choices`` still works, or has an equivalent:

+--------------------------------------------------+----------------------------------------------------------+
| ``Choices``                                      | Class syntax                                             |
+==================================================+==========================================================+
| ``Choices(('ONLINE', 1, 'Online'), ...)``        | ``ONLINE = Choice(1, 'Online')``                         |
+--------------------------------------------------+----------------------------------------------------------+
| 4th tuple entry: attributes dict                 | ``Choice(1, 'Online', icon='on')``                       |
+--------------------------------------------------+----------------------------------------------------------+
| ``STATES.ONLINE`` (value), ``STATES['ONLINE']``, | same                                                     |
| ``STATES['SUBSET']``                             |                                                          |
+--------------------------------------------------+----------------------------------------------------------+
| ``STATES.ONLINE.display``, ``.constant``,        | same at runtime (see `Known limits`_)                    |
| ``.choice_entry``, chained attributes            |                                                          |
+--------------------------------------------------+----------------------------------------------------------+
| ``choices=STATES``, ``STATES.choices``           | same                                                     |
+--------------------------------------------------+----------------------------------------------------------+
| ``for_*``, ``has_*``, ``in``, iteration,         | same                                                     |
| ``len``, ``STATES[0]``                           |                                                          |
+--------------------------------------------------+----------------------------------------------------------+
| ``STATES == ((1, 'Online'), ...)``               | ``STATES.as_choices == ...``                             |
+--------------------------------------------------+----------------------------------------------------------+
| ``bool(STATES)`` is ``False`` without choices    | always ``True`` (it is a class)                          |
+--------------------------------------------------+----------------------------------------------------------+
| ``repr(STATES)`` (the list ``repr``)             | the class ``repr``. ``repr(STATES.as_choices)`` gives    |
|                                                  | the list ``repr``                                        |
+--------------------------------------------------+----------------------------------------------------------+
| ``Choices(*generated_tuples)``                   | ``add_choices(**{...})`` on an empty class, or           |
|                                                  | ``types.new_class``                                      |
+--------------------------------------------------+----------------------------------------------------------+
| ``isinstance(STATES, list)``, list methods, list | ``STATES.as_choices``, or ``list(STATES)``               |
| operators (``BLANK_CHOICE_DASH + STATES``)       | (``BLANK_CHOICE_DASH + list(STATES)``)                   |
+--------------------------------------------------+----------------------------------------------------------+
| ``entries``, ``constants``, ``values``,          | same                                                     |
| ``displays``, ``subsets``                        |                                                          |
+--------------------------------------------------+----------------------------------------------------------+
| ``dict_class=OrderedDict``, ``OrderedChoices``   | ``dict_class = OrderedDict`` in the body                 |
+--------------------------------------------------+----------------------------------------------------------+
| ``mutable=False``                                | ``mutable = False`` in the body                          |
+--------------------------------------------------+----------------------------------------------------------+
| subset name as first argument, or ``name=``      | ``NAME = Subset(...)``                                   |
+--------------------------------------------------+----------------------------------------------------------+
| ``add_subset(name, constants)``                  | same                                                     |
+--------------------------------------------------+----------------------------------------------------------+
| ``extract_subset(*constants)``                   | same                                                     |
+--------------------------------------------------+----------------------------------------------------------+
| ``add_choices('SUBSET', *tuples)`` or            | ``add_choices('SUBSET', NEW=Choice(...))``               |
| ``add_choices(*tuples, name='SUBSET')``          |                                                          |
+--------------------------------------------------+----------------------------------------------------------+
| ``AutoDisplayChoices(('BAD', 10), ...)``         | ``BAD = Choice(10)`` (add ``dict_class = OrderedDict``   |
|                                                  | for the same dict type: ``AutoDisplayChoices`` uses      |
|                                                  | ``OrderedDict`` by default)                              |
+--------------------------------------------------+----------------------------------------------------------+
| ``AutoChoices('BAD', ...)``                      | ``BAD = Choice()`` (same remark on ``dict_class``)       |
+--------------------------------------------------+----------------------------------------------------------+
| ``AutoChoices(('GOOD', None, 'Yeah'))``          | ``GOOD = Choice(display='Yeah')``                        |
+--------------------------------------------------+----------------------------------------------------------+
| ``display_transform=``, ``value_transform=``     | class attribute in the body (``staticmethod``)           |
| (argument or class attribute)                    |                                                          |
+--------------------------------------------------+----------------------------------------------------------+
| custom ``ChoiceEntryClass`` (subclass of         | ``choices_class = MyChoices`` in the body (set           |
| ``Choices``)                                     | ``dict_class`` too)                                      |
+--------------------------------------------------+----------------------------------------------------------+
| a ``ChoiceEntry`` passed to ``Choices(...)`` or  | no equivalent: declare a ``Choice`` with the same        |
| ``add_choices``                                  | value, display and attributes                            |
+--------------------------------------------------+----------------------------------------------------------+
| ``NamedExtendedChoiceFormField(STATES)``         | same                                                     |
+--------------------------------------------------+----------------------------------------------------------+
| lazy displays, pickling of values and entries    | same                                                     |
+--------------------------------------------------+----------------------------------------------------------+
| ``copy(STATES)`` (a new list)                    | ``STATES`` itself (a class)                              |
+--------------------------------------------------+----------------------------------------------------------+
| templates                                        | same (``do_not_call_in_templates``)                      |
+--------------------------------------------------+----------------------------------------------------------+
| subclass of ``Choices`` with new methods         | subclass of ``ChoicesClass`` with class methods          |
+--------------------------------------------------+----------------------------------------------------------+
| ``add_subset`` on a ``Choices`` that is not      | same (it works)                                          |
| mutable                                          |                                                          |
+--------------------------------------------------+----------------------------------------------------------+
| ``STATES['constants']``, or any attribute name   | ``KeyError``: only constants and subsets are keys. Use   |
| as a key                                         | the attribute (``STATES.constants``)                     |
+--------------------------------------------------+----------------------------------------------------------+
| pickling of a ``Choices`` instance (by value)    | the class is pickled by reference: it must be            |
|                                                  | importable. A class built in a function or with          |
|                                                  | ``types.new_class``, or choices added at run time, do    |
|                                                  | not cross processes. ``pickle.dumps(STATES.as_choices)`` |
|                                                  | pickles the data by value                                |
+--------------------------------------------------+----------------------------------------------------------+
| ``STATES.ChoiceEntryClass``                      | ``STATES.as_choices.ChoiceEntryClass``                   |
+--------------------------------------------------+----------------------------------------------------------+
| constant names ``mutable``, ``as_choices``,      | refused (``ValueError``): they are attributes of the     |
| ``choices_class``, ``do_not_call_in_templates``, | class or of its metaclass                                |
| ``display_transform``, ``value_transform``,      |                                                          |
| ``mro``, names that start with ``__``, and other |                                                          |
| names of the class accepted                      |                                                          |
+--------------------------------------------------+----------------------------------------------------------+
| ``bool`` values refused (``TypeError``)          | same                                                     |
+--------------------------------------------------+----------------------------------------------------------+
| attribute names ``count``, ``index``, names that | refused (``ValueError``)                                 |
| start with ``_``, ``choice``, ``attributes``,    |                                                          |
| ``choice_entry``, ``original_value``,            |                                                          |
| ``creator_type`` accepted (they break the entry  |                                                          |
| or the value)                                    |                                                          |
+--------------------------------------------------+----------------------------------------------------------+

Known limits
''''''''''''

Type checkers (mypy and pyright, in strict mode) infer ``STATES.ONLINE`` as an ``int`` for
``Choice(1, ...)``, and as a ``str`` for ``Choice()``. The subsets are ``Choices``. But:

* ``STATES.ONLINE.display`` works at runtime, but type checkers reject it: the value is typed ``int``,
  and Python has no intersection type. The typed way is ``STATES.for_constant('ONLINE').display``.
* The additional attributes are typed ``Any``.
* A ``value_transform`` that does not return a ``str`` gives a wrong type for ``Choice()``. Give the
  type: ``Choice[int]()``.
* The constants and the subsets added with ``add_choices`` and ``add_subset`` are unknown to type
  checkers. Use ``STATES['ARCHIVED']`` or ``STATES.for_constant('ARCHIVED')``.
* A transform function assigned without ``staticmethod`` is an error in mypy (pyright accepts it).
  A ``def`` transform in the body without ``@staticmethod`` is an error in both checkers.
  A ``staticmethod(lambda ...)`` is an error in pyright.
* The subsets and ``as_choices`` are typed ``Choices``, even with a custom ``choices_class``.
* The arguments of ``Subset`` are not checked by type checkers.

Edge cases
''''''''''

* ``STATES.as_choices`` is the internal ``Choices`` instance. Use it read only. It is not protected:
  ``add_subset``, ``append``, ``sort``, ``clear``, ``__setitem__`` and ``setattr`` on it work, and
  change the state of the class. Only its ``add_choices`` raises ``RuntimeError``.
* There is no guard on ``setattr`` and ``delattr`` on the class: ``STATES.ONLINE = 5`` and
  ``del STATES.ONLINE`` replace or remove the choice without an error. This is not supported.
* If the ``__init_subclass__`` of a parent raises, the class is not created and its ``Choice`` objects
  can be used again. The other effects of this ``__init_subclass__`` (for example a registry) are
  not undone.
* In the ``__init_subclass__`` of a parent, the choices API of the new class (``for_value``,
  ``STATES.choices``...) raises ``RuntimeError``: the class is not ready yet.
* With a normal base class that holds a ``Choice`` (for example ``Normal.X = Choice(1)``), the body of
  a choices class cannot use the name ``X`` (``TypeError``), and ``Child.X`` raises ``AttributeError``.
* A name of a method of the type of the value (for example ``title`` or ``upper`` for a ``str``) is
  accepted as an attribute name. The attribute hides the method on the value.
* A custom ``choices_class`` that raises in ``_convert_choices`` can leave ``add_choices`` half done.
  With the built-in ``Choices`` classes, ``add_choices`` changes nothing if it fails.

Notes
-----

* You also have a very basic field (``NamedExtendedChoiceFormField```) in ``extended_choices.fields`` which accept constant names instead of values
* Feel free to read the source to learn more about this little Django app.
* You can declare your choices where you want. My usage is in the ``models.py`` file, just before the class declaration.

Compatibility
-------------

The version ``1.0`` provided a totally new API, and compatibility with the previous one
(``0.4.1``) was removed in ``1.1``. The last version with the compatibility was ``1.0.7``.

If you need this compatibility, you can use a specific version by pinning it in your requirements.

License
-------

Available under the BSD_ License. See the ``LICENSE`` file included

Python/Django versions support
------------------------------

We support the Django versions that are `officially supported by Django`_, each with the
Python versions that Django supports for it:

+----------------+-------------------------------------------------+
| Django version | Python versions                                 |
+----------------+-------------------------------------------------+
| 5.2 (LTS)      | 3.10, 3.11, 3.12, 3.13, 3.14                    |
+----------------+-------------------------------------------------+
| 6.0            | 3.12, 3.13, 3.14                                |
+----------------+-------------------------------------------------+
| 6.1            | 3.12, 3.13, 3.14, 3.15                          |
+----------------+-------------------------------------------------+

For older versions of Django or Python, use the version ``1.3.3`` of this library.


Type hints
----------

The library is typed (it ships a ``py.typed`` file, see `PEP 561`_). We check it with mypy and
pyright, both in strict mode.

Some parts of the library are dynamic, so their types are not precise:

* The constants and the subsets are attributes created at runtime (``STATES.ONLINE``,
  ``STATES.NOT_ONLINE``). Type checkers accept them, with the type ``Any``.
* The ``constant`` attribute of a ``ChoiceEntry`` is a ``str``. Its ``value`` and ``display``
  attributes, and its additional attributes, have the type ``Any``.
* With the class syntax (``ChoicesClass``), the constants have the type of their value:
  ``STATES.ONLINE`` is an ``int`` for ``Choice(1, ...)``. See "Known limits" in
  `Declare choices with a class`_.

A subset has the type of the ``Choices`` it comes from: ``extract_subset`` called on an
``AutoChoices`` instance returns an ``AutoChoices`` instance.


Tests
-----

To run tests from the code source, create a virtualenv or activate one, install Django, then::

    python -m extended_choices.tests


We also provides some quick doctests in the code documentation. To execute them::

    python -m extended_choices



Source code
-----------

The source code is available on Github_.


Developing
----------

If you want to participate in the development of this library, you'll need ``Django``
installed in your virtualenv. If you don't have it, simply run::

    pip install -r requirements-dev.txt

Don't forget to run the tests ;)

Feel free to propose a pull request on Github_!

A few minutes after your pull request, tests will be executed on `GitHub Actions`_ for all the
versions of python and Django we support.


Documentation
-------------

You can find the documentation on ReadTheDoc_

To update the documentation, you'll need some tools::

    pip install -r requirements-makedoc.txt

Then go to the ``docs`` directory, and run::

    make html

Author
------
Written by Stephane "Twidi" Angel <s.angel@twidi.com> (http://twidi.com), originally for http://www.liberation.fr

.. _choices: http://docs.djangoproject.com/en/1.5/ref/models/fields/#choices
.. _Django: http://www.djangoproject.com/
.. _Github: https://github.com/twidi/django-extended-choices
.. _GitHub Actions: https://github.com/twidi/django-extended-choices/actions/workflows/tests.yml
.. _PEP 561: https://peps.python.org/pep-0561/
.. _officially supported by Django: https://www.djangoproject.com/download/#supported-versions
.. _ReadTheDoc: http://django-extended-choices.readthedocs.org
.. _BSD: http://opensource.org/licenses/BSD-3-Clause

.. |PyPI Version| image:: https://img.shields.io/pypi/v/django-extended-choices.png
   :target: https://pypi.python.org/pypi/django-extended-choices
   :alt: PyPI Version
.. |Python Versions| image:: https://img.shields.io/pypi/pyversions/django-extended-choices
   :target: https://pypi.org/project/django-extended-choices/
   :alt: Supported Python versions
.. |Django Versions| image:: https://img.shields.io/pypi/frameworkversions/django/django-extended-choices
   :target: https://pypi.org/project/django-extended-choices/
   :alt: Supported Django versions
.. |Build Status| image:: https://github.com/twidi/django-extended-choices/actions/workflows/tests.yml/badge.svg
   :target: https://github.com/twidi/django-extended-choices/actions/workflows/tests.yml
   :alt: Build Status on GitHub Actions
.. |Doc Status| image:: https://readthedocs.org/projects/django-extended-choices/badge/?version=latest
   :target: http://django-extended-choices.readthedocs.org
   :alt: Documentation Status on ReadTheDoc
